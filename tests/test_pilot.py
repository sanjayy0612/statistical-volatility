"""Fictional fixtures only: exact-copy repair and backward candle coverage."""
from copy import deepcopy

import pandas as pd
from pandas.testing import assert_frame_equal

from iv_arb.data.pilot import repair_exact_copies, coverage_snapshots
from iv_arb.data.sample_audit import flag_sample


def test_identical_copy_repair_is_reversible_and_preserves_values():
    raw = pd.DataFrame({'id':['a','a','b'],'ts':[1,1,2],'price':[100.,100.,200.]},index=[5,5,7])
    original = raw.copy(deep=True)
    clean, rejected, ledger = repair_exact_copies(raw,['id','ts'])
    assert_frame_equal(raw,original)
    assert rejected.empty
    assert clean.price.tolist()==[100.,200.]
    assert ledger.decision.tolist()==['kept','identical_copy_removed','kept']
    assert ledger.kept_source_row.tolist()==[1,1,3]
    reconstructed = clean.set_index('_source_row').loc[ledger.kept_source_row].reset_index(drop=True)
    assert_frame_equal(reconstructed,raw.reset_index(drop=True))
    again, rejected, again_ledger=repair_exact_copies(clean.drop(columns='_source_row'),['id','ts'])
    assert len(again)==2 and rejected.empty and again_ledger.decision.eq('kept').all()


def test_conflicting_key_rejects_all_even_if_two_rows_are_equal():
    raw=pd.DataFrame({'id':['a','a','a','b'],'price':[100.,100.,101.,200.]})
    clean,rejected,ledger=repair_exact_copies(raw,['id'])
    assert clean.id.tolist()==['b']
    assert len(rejected)==3
    assert ledger.loc[:2,'decision'].eq('conflicting_key_rejected').all()
    assert ledger.loc[:2,'kept_source_row'].isna().all()


def test_metadata_difference_also_prevents_repair():
    raw=pd.DataFrame({'id':['a','a'],'price':[100.,100.],'source':['x','y']})
    clean,rejected,_=repair_exact_copies(raw,['id'])
    assert clean.empty and len(rejected)==2


def settings():
    return {'sessions':['2023-07-17','2023-07-18'],
            'session_clock':{'open':'09:15','close':'09:25'}, 'snapshot_minutes':5,
            'max_bar_end_age_seconds':60,'availability_lag_seconds_assumption':1,
            'spot_distance_screen':0.02}


def observations(ts='2023-07-17T03:48:00Z'):
    opts=pd.DataFrame([{'timestamp':pd.Timestamp(ts),'symbol':'NIFTY','trading_day':ts[:10],
                       'expiry':'2023-07-27','strike':strike,'option_type':kind,'close':100.}
                      for strike in [19800,20200] for kind in ['CE','PE']])
    spot=pd.DataFrame([{'timestamp':pd.Timestamp(ts),'symbol':'NIFTY','trading_day':ts[:10],'close':20000.}])
    return opts,spot


def test_coverage_preserves_gaps_and_never_crosses_sessions():
    options,spot=observations()
    result=coverage_snapshots(options,spot,settings())
    n=result[result.symbol=='NIFTY'].reset_index(drop=True)
    assert n.presence_candidate_only.tolist()==[True,False,False,False]
    assert n.paired_strikes.tolist()==[2,0,0,0]
    assert n.spot.isna().tolist()==[False,True,True,True]
    assert not result[result.symbol=='BANKNIFTY'].presence_candidate_only.any()


def test_unavailable_bar_and_future_changes_do_not_change_past_coverage():
    options,spot=observations('2023-07-17T03:49:00Z')
    result=coverage_snapshots(options,spot,settings())
    assert not result.presence_candidate_only.any()  # end 03:50 + one second is too late
    options,spot=observations()
    future_options,future_spot=observations('2023-07-17T03:53:00Z')
    full_options=pd.concat([options,future_options],ignore_index=True)
    full_spot=pd.concat([spot,future_spot],ignore_index=True)
    before=coverage_snapshots(full_options,full_spot,settings())
    full_spot.loc[1,'close']=50000.
    after=coverage_snapshots(full_options,full_spot,settings())
    cutoff=pd.Timestamp('2023-07-17T03:50:00Z')
    assert_frame_equal(before[before.grid_ts<=cutoff],after[after.grid_ts<=cutoff])
    later=after[(after.symbol=='NIFTY')&(after.grid_ts==pd.Timestamp('2023-07-17T03:55:00Z'))]
    assert not later.presence_candidate_only.any()


def test_vectorized_flags_match_explicit_row_reason_order():
    from test_public_sample import fixture
    frame=pd.concat([fixture(),fixture()],ignore_index=True)
    frame.loc[0,'high']=float('inf')
    checked,flags=flag_sample(frame)
    expected=flags.apply(lambda row:';'.join(flags.columns[row]),axis=1)
    assert checked.sample_quality_reasons.tolist()==expected.tolist()
