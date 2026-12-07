"""Audit saved trials, then summarize independent seeds. Does not run simulations."""
import argparse,ast,csv,gzip,itertools,json,math
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import t as student_t
from experiments.revision.R2_05_scalability.common import read_json, write_json, digest

METRICS=['throughput','completion_fraction','planning_seconds','source_success_percent','original_formula_pure_seconds',
         'observer_adjusted_pure_seconds','native_loop_wall_seconds','trial_wall_seconds','worker_wall_seconds',
         'segment_seconds','segment_mean','segment_p95','batch_planning_p95','waiting_time','flow_time','restricted_flow_time',
         'queue_length','backlog','arrived','completed','unfinished','final_queue','actual_arrival_rate',
         'traffic_encounter_rate','traffic_eligible_moves']

def write_csv(path,rows,fields=None):
    fields=fields or list(dict.fromkeys(k for r in rows for k in r))
    with Path(path).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)

def gz_records(path):
    with gzip.open(path,'rt',encoding='utf-8') as f:
        for line in f:
            if line.strip():yield json.loads(line)


def audit_trial(folder,w,row):
    """Check retained input/task/aggregate consistency, using task records and aggregate results."""
    issues=[]
    def check(ok,message):
        if not ok:issues.append(message)
    check(row.get('workload_hash')==w['workload_hash'],'workload hash differs')
    check(digest({k:v for k,v in w.items() if k!='workload_hash'})==w['workload_hash'],'input payload hash differs')
    if row.get('status')!='completed' or not row.get('eligible'):return issues+['not a complete eligible trial']
    try:
        requests=read_json(folder/'requests.json'); byid={r['id']:r for r in requests}
        supplied={r['id']:r for r in w['requests'] if r['release']<=row['observed_time']}
        check(len(byid)==len(requests) and set(byid)==set(supplied),'ledger/input ID mismatch')
        done=[r for r in requests if r['completion'] is not None]; end=row['observed_time']
        check(end==w['case']['horizon'],'incomplete horizon')
        check(len(done)==row['completed'] and len(requests)==row['arrived'],'task count mismatch')
        check(row['arrived']==row['completed']+row['final_queue']+row['active_tasks'],'task conservation mismatch')
        for r in requests:
            check(all(r[k]==supplied[r['id']][k] for k in ['id','release','pickup','dropoff']),'request input mismatch')
            stop=r['completion'] if r['completion'] is not None else end
            check(math.isclose(r['queue_wait']+r['assigned_wait']+r['movement_time'],stop-r['release'],abs_tol=1e-9),'request lifetime mismatch')
        def avg(values):return sum(values)/len(values) if values else None
        for metric,value in [('throughput',len(done)/end),('waiting_time',avg([r['queue_wait']+r['assigned_wait'] for r in done])),
                             ('flow_time',avg([r['completion']-r['release'] for r in done])),
                             ('restricted_flow_time',avg([r['restricted_flow_time'] for r in requests]))]:
            check(row.get(metric) is None if value is None else math.isclose(row[metric],value,rel_tol=1e-9,abs_tol=1e-9),metric+' mismatch')
    except Exception as exc:issues.append('ledger audit error: '+repr(exc))
    return sorted(set(issues))

def statistics(values):
    values=[float(v) for v in values if v is not None and math.isfinite(float(v))];n=len(values)
    if not n:return dict(n=0,mean=None,std=None,ci_low=None,ci_high=None)
    mean=float(np.mean(values))
    if n<2:return dict(n=n,mean=mean,std=None,ci_low=None,ci_high=None)
    std=float(np.std(values,ddof=1));half=float(student_t.ppf(.975,n-1))*std/math.sqrt(n)
    return dict(n=n,mean=mean,std=std,ci_low=mean-half,ci_high=mean+half)

def contrasts():
    return [('fleet','A_fleet30','A_fleet10'),('fleet','A_fleet30','A_fleet50'),
        ('map_fixed_fleet','A_open_base','A_map2_fixed'),('map_fixed_fleet','A_open_base','A_map3_fixed'),
        ('map_fixed_density','A_open_base','A_map2_density'),('map_fixed_density','A_open_base','A_map3_density'),
        ('arrival_rate','A_open_base','A_rate0.25'),('arrival_rate','A_open_base','A_rate1.0'),('arrival_rate','A_open_base','A_rate2.0'),
        ('traffic_coupling','B_traffic_dispersed','B_traffic_intermediate'),('traffic_coupling','B_traffic_dispersed','B_traffic_shared')]

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path)
    a=p.parse_args();base=a.input.resolve();out=(a.output or base/'analysis').resolve();out.mkdir(parents=True,exist_ok=True)
    manifest=read_json(base/'manifest.json');spec=manifest['spec'];rows=[];attempts=[];audit=[];workloads={}
    for trial in manifest['trials']:
        w=read_json(base/trial['workload']);workloads[(trial['case'],trial['seed'])]=w;chosen=False
        for attempt in trial['attempts']:
            folder=base/attempt['directory'];rpath=folder/'result.json'
            if not rpath.exists():
                attempts.append(dict(case=trial['case'],seed=trial['seed'],attempt=attempt['directory'],state=attempt['state'],eligible=False,reason='no result; retain logs/progress/PID'));continue
            r=read_json(rpath)['row'];issues=audit_trial(folder,w,r)
            if r.get('execution_hash')!=spec['execution_hash']:issues.append('source hash mismatch')
            if r.get('purpose')!=spec['purpose']:issues.append('purpose mismatch; never combine smoke and formal')
            if attempt.get('returncode')!=0:issues.append('worker exit not zero')
            valid=not issues and r.get('eligible',False)
            audit.append(dict(case=trial['case'],seed=trial['seed'],attempt=attempt['directory'],valid=valid,issues=issues,audit_scope='task_ledger_and_aggregates'))
            attempts.append(dict(case=trial['case'],seed=trial['seed'],attempt=attempt['directory'],state=r.get('status'),eligible=valid,reason='; '.join(issues)))
            if valid and not chosen:
                rows.append(dict(r,audit_valid=True,attempt_directory=str(folder)));chosen=True
        if not chosen:
            rows.append(dict(case=trial['case'],seed=trial['seed'],status=trial['state'],eligible=False,audit_valid=False,
                             purpose=spec['purpose'],reason='no completed audited attempt'))
    # Source input matching is checked independently of performance outcomes.
    matching=[]
    for seed in spec['seeds']:
        group=[workloads[(c,seed)] for c in ['B_traffic_dispersed','B_traffic_intermediate','B_traffic_shared'] if (c,seed) in workloads]
        if len(group)!=3:continue
        equal={k:len({w[k] for w in group})==1 for k in ['map_hash','release_hash','pickup_hash','initial_positions_hash']}
        equal['distance_sequence']=all([r['intrinsic_distance'] for r in w['requests']]==[r['intrinsic_distance'] for r in group[0]['requests']] for w in group)
        equal['destination_marginals']=all(Counter(tuple(r['dropoff']) for r in w['requests'])==Counter(tuple(r['dropoff']) for r in group[0]['requests']) for w in group)
        matching.append(dict(seed=seed,valid=all(equal.values()),checks=equal))
    summary=[];wide=[]
    for c in spec['cases']:
        allr=[r for r in rows if r['case']==c['name']];valid=[r for r in allr if r.get('audit_valid')]
        meta=dict(case=c['name'],map=c['map'],fleet=c['fleet'],tiles=c['tiles'],arrival_rate=c['arrival_rate'],mode=c['mode'],
                  n_expected=len(allr),n_valid=len(valid),purpose=spec['purpose'])
        flat=dict(meta)
        for metric in METRICS:
            stat=statistics([r.get(metric) for r in valid]);summary.append(dict(meta,metric=metric,**stat))
            for k,v in stat.items():flat[metric+'_'+k]=v
        wide.append(flat)
    paired=[]
    for family,baseline,other in contrasts():
        for metric in ['throughput','completion_fraction','planning_seconds']+(['traffic_encounter_rate'] if family=='traffic_coupling' else []):
            left={r['seed']:r.get(metric) for r in rows if r['case']==baseline and r.get('audit_valid') and r.get(metric) is not None}
            right={r['seed']:r.get(metric) for r in rows if r['case']==other and r.get('audit_valid') and r.get(metric) is not None}
            seeds=sorted(left.keys()&right.keys());d=[right[s]-left[s] for s in seeds]
            if not seeds:continue
            stat=statistics(d);pvalue=None
            if len(d)>1:
                permutations=[abs(sum(x*sgn for x,sgn in zip(d,signs))) for signs in itertools.product([-1,1],repeat=len(d))]
                pvalue=sum(x>=abs(sum(d))-1e-12 for x in permutations)/len(permutations)
            paired.append(dict(family=family,baseline=baseline,other=other,metric=metric,seeds=','.join(map(str,seeds)),
                               contrast='other minus baseline',**stat,sign_flip_p_unadjusted=pvalue))
    for family in {r['family'] for r in paired}:
        tests=sorted([r for r in paired if r['family']==family and r['sign_flip_p_unadjusted'] is not None],key=lambda x:x['sign_flip_p_unadjusted'])
        bound=0.
        for i,r in enumerate(tests):bound=max(bound,(len(tests)-i)*r['sign_flip_p_unadjusted']);r['sign_flip_p_holm']=min(1.,bound)
    write_csv(out/'trial_results.csv',rows);write_csv(out/'trial_audit.csv',attempts,fields=['case','seed','attempt','state','eligible','reason'])
    write_csv(out/'summary_long.csv',summary);write_csv(out/'summary_results.csv',wide)
    write_csv(out/'paired_contrasts.csv',paired,fields=['family','baseline','other','metric','seeds','contrast','n','mean','std','ci_low','ci_high','sign_flip_p_unadjusted','sign_flip_p_holm'])
    write_json(out/'raw_audit.json',audit);write_json(out/'traffic_matching.json',matching)
    status=dict(audit_scope='task_ledger_and_aggregates',purpose=spec['purpose'],seeds=spec['seeds'],condition_count=len(spec['cases']),full_formal_matrix_planned=spec['purpose']=='formal' and len(spec['cases'])==14 and spec['seeds']==list(range(1001,1006)),planned_trials=len(manifest['trials']),valid_trials=sum(r.get('audit_valid',False) for r in rows),
        incomplete_or_invalid=sum(not r.get('audit_valid',False) for r in rows),execution_hash=spec['execution_hash'],
        independent_unit='seed',confidence_interval='two-sided 95% Student t interval across seeds; sample SD (ddof=1); no CI for n=1',
        sign_flip='paired exact sign-flip; Holm within each axis across listed primary metrics; with five pairs the minimum two-sided raw p is 0.0625',
        no_physical_correctness_check=True,traffic_matching_valid=all(r['valid'] for r in matching))
    write_json(out/'analysis_status.json',status)
    report=['# Result audit', '', 'Purpose: **'+spec['purpose']+'**.', '',f"Audited valid trials: {status['valid_trials']}/{status['planned_trials']}. No missing or failed trial was imputed.",
            '', 'Statistics use independent seeds, never tasks or frames. No confidence interval is computed for n=1.',
            '', 'Completion fraction is completed/released; the paper success percentage completed/net-assigned is separate.',
            '', 'Planning time is cumulative original batch work with measured observer callback time subtracted. Pure-time and total-wall scopes are separate columns.',
            '', 'These checks cover retained task ledgers and aggregates. Position, traffic-exposure and movement replay are not performed.',
            '', 'Traffic labels denote fixed OD pairings, not proven low/medium/high realized congestion. Read traffic metrics and paired intervals before making a congestion-gradient claim.']
    if spec['purpose']!='formal':report+=['','**VALIDATION ONLY. Do not use these results or figures as formal manuscript evidence.**']
    (out/'audit_report.md').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print(json.dumps(status,indent=2));return 0 if status['incomplete_or_invalid']==0 and status['traffic_matching_valid'] else 2

if __name__=='__main__':raise SystemExit(main())
