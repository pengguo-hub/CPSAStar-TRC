"""Audit existing runs and compare arms / OD modes. No simulations are launched."""
from pathlib import Path
from collections import Counter
import argparse,itertools,json
import numpy as np
import pandas as pd
from scipy.stats import t,ttest_1samp
from experiments.revision.R2_04_operational_metrics.workload import write_json, digest, validate_workload
from experiments.revision.R2_04_operational_metrics.provenance import cached_result, execution_sources, file_hash

PRIMARY=['throughput','waiting_time','flow_time','queue_length']
AUX=['queue_waiting_time','execution_stall_time','movement_time','active_stalled_queue','mean_active_fraction','completed_only_service_time','completed_only_flow','completed','unfinished_fraction','planning_seconds','requeues']
def close(a,b):assert np.isclose(a,b,rtol=1e-10,atol=1e-8),(a,b)
def audit_one(result,w):
    """Check retained task ledgers and aggregates; position replay is unavailable."""
    r=result['row']; H=w['case']['horizon']; records=result['requests']
    req={q['id']:q for q in records}; done=[q for q in records if q['completion'] is not None]
    assert len(req)==len(records)==len(w['requests'])
    assert r['observed_time']==H and r['completed']==len(done)
    for source in w['requests']:
        q=req[source['id']]; assert all(q[k]==v for k,v in source.items())
        end=q['completion'] if q['completion'] is not None else H
        close(q['queue_wait']+q['assigned_wait']+q['movement_time'],end-q['release'])
    n=len(req); assert n>0
    close(r['throughput'],len(done)/H)
    close(r['waiting_time'],sum(q['queue_wait']+q['assigned_wait'] for q in records)/n)
    close(r['flow_time'],sum((q['completion'] if q['completion'] is not None else H)-q['release'] for q in records)/n)
    close(r['movement_time'],sum(q['movement_time'] for q in records)/n)
    close(r['static_congestion_potential'],w['reference_overlap'])
    assert result['settings']['wait_penalty_coefficient']==(1 if r['variant']=='full' else 0)
    assert result['settings']['local_priority_congestion_coefficient']==(.5 if r['variant']=='full' else 0)
    return dict(verified=True,requests=n,audit_scope='task_ledger_and_aggregates')
def ci(x):
    x=np.asarray(x,float);mu=float(x.mean()) if len(x) else np.nan
    if len(x)<2:return mu,np.nan,np.nan
    h=t.ppf(.975,len(x)-1)*x.std(ddof=1)/np.sqrt(len(x));return mu,mu-h,mu+h
def signflip(x):
    x=np.asarray(x,float)
    if len(x)>20:return np.nan
    return float(np.mean([abs(np.mean(x*np.array(s)))>=abs(x.mean())-1e-12 for s in itertools.product([-1,1],repeat=len(x))])) if len(x)>1 else np.nan
def summarize(g,metric,kind,group):
    a,al,ah=ci(g.left);b,bl,bh=ci(g.right);v,lo,hi=ci(g.delta)
    return dict(comparison=kind,group=group,metric=metric,n=len(g),left_mean=a,left_ci_low=al,left_ci_high=ah,right_mean=b,right_ci_low=bl,right_ci_high=bh,
                mean_difference=v,ci95_low=lo,ci95_high=hi,relative_difference_percent=100*v/b if b else np.nan,
                p_exact=signflip(g.delta),p_paired_t=float(ttest_1samp(g.delta,0).pvalue) if len(g)>1 and g.delta.std()>0 else np.nan,
                status='estimable' if len(g)>1 else 'one_seed_descriptive_only')
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('results',type=Path);a=ap.parse_args();out=a.results
    m=json.loads((out/'run_manifest.json').read_text());p=m['plan'];assert m['execution_sources']==execution_sources(),'Runtime differs; use the exact saved source snapshot'
    for name,h in m['execution_sources'].items():assert file_hash(out/'source_snapshot'/name)==h
    audits=[];rows=[]
    for c in p['cases']:
      for seed in p['seeds']:
        w=json.loads((out/'workloads'/f'{c["name"]}_{seed}.json').read_text());validate_workload(w)
        for v in p['variants']:
            key=f'{c["name"]}_{seed}_{v}';j=json.loads((out/'jobs'/f'{key}.json').read_text());j['workload_file']=str((out/'workloads'/f'{c["name"]}_{seed}.json').resolve())
            attempts=list((out/'attempts'/key).glob('*/attempt.json'))
            info=dict(case=c['name'],map=c['map'],fleet=c['fleet'],mode=c['od_mode'],seed=seed,variant=v,verified=False,
                      status='unfinished' if attempts else 'planned',attempt_count=len(attempts),reason='')
            try:
                result=cached_result(out,key,j)
                if result is not None:
                    info['status']=result['row']['status']
                    if info['status']=='completed':info.update(audit_one(result,w));rows.append(result['row'])
            except Exception as ex:info['status']='invalid_data';info['reason']=repr(ex)
            audits.append(info)
      print('AUDITED',c['name'],flush=True)
    return summarize_records(audits,rows,out,p['purpose'],p['seeds'])

def summarize_records(audits,rows,out,purpose,seeds):
    audit=pd.DataFrame(audits);audit['pair_valid']=audit.groupby(['case','seed']).verified.transform(lambda x:len(x)==2 and x.all());audit.to_csv(out/'trial_audit.csv',index=False)
    d=pd.DataFrame(rows);d.to_csv(out/'audited_metrics.csv',index=False)
    if d.empty:raise SystemExit('No verified complete records; inspect trial_audit.csv')
    long=[];ss=[]
    for (case,seed),g in d.groupby(['case','seed']):
        if set(g.variant)!={'full','control'}:continue
        f=g[g.variant=='full'].iloc[0];c=g[g.variant=='control'].iloc[0];assert f.workload_hash==c.workload_hash
        for metric in PRIMARY+AUX:
            if pd.notna(f.get(metric)) and pd.notna(c.get(metric)):long.append(dict(comparison='Full-Control',group=case,metric=metric,seed=seed,left=f[metric],right=c[metric],delta=f[metric]-c[metric]))
    for (mp,n,arm,seed),g in d.groupby(['map','fleet','variant','seed']):
        g=g.set_index('od_mode')
        for mode in ['intermediate','shared']:
            if 'dispersed' not in g.index or mode not in g.index:continue
            for metric in PRIMARY+AUX:
                l=g.loc[mode].get(metric);r=g.loc['dispersed'].get(metric)
                if pd.notna(l) and pd.notna(r):long.append(dict(comparison=mode+'-dispersed',group=f'{mp}_N{n}_{arm}',metric=metric,seed=seed,left=l,right=r,delta=l-r))
    ld=pd.DataFrame(long);ld.to_csv(out/'paired_seed_differences.csv',index=False)
    for (kind,group,metric),g in ld.groupby(['comparison','group','metric']):ss.append(summarize(g,metric,kind,group))
    stats=pd.DataFrame(ss)
    for _,g in stats[stats.metric.isin(PRIMARY)].groupby(['comparison','group']):
        vals=g.p_exact.dropna().sort_values();prev=0
        for k,(ix,v) in enumerate(vals.items()):prev=max(prev,(len(vals)-k)*v);stats.loc[ix,'p_holm_four']=min(1,prev)
    stats.to_csv(out/'paired_statistics.csv',index=False)
    armmeans=[]
    valid=audit[audit.pair_valid][['case','seed']].drop_duplicates()
    paired=d.merge(valid,on=['case','seed'],how='inner')
    for (case,mp,n,mode,arm),g in paired.groupby(['case','map','fleet','od_mode','variant']):
        for metric in PRIMARY+AUX:
            if metric in g and g[metric].notna().any():mu,lo,hi=ci(g[metric].dropna());armmeans.append(dict(case=case,map=mp,fleet=n,mode=mode,variant=arm,metric=metric,n=int(g[metric].notna().sum()),mean=mu,ci95_low=lo,ci95_high=hi))
    pd.DataFrame(armmeans).to_csv(out/'summary_results.csv',index=False)
    status=dict(audit_scope='task_ledger_and_aggregates',purpose=purpose,planned=len(audit),verified=int(audit.verified.sum()),valid_pairs=int(audit.groupby(['case','seed']).pair_valid.first().sum()),all_valid=bool(audit.verified.all()),seeds=seeds,formal_experiment=purpose=='formal')
    write_json(out/'analysis_status.json',status);print(json.dumps(status,indent=2));return 0 if status['all_valid'] else 2
if __name__=='__main__':raise SystemExit(main())
