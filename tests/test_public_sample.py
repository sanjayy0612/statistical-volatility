"""Fictional unit fixtures for the untrusted public-data inspection path."""
import pandas as pd
import pytest
from iv_arb.data.sample_audit import flag_sample, official_comparison


def fixture():
    return pd.DataFrame({'timestamp':pd.to_datetime(['2023-06-19T04:00:00Z']),
        'symbol':['NIFTY'],'trading_day':['2023-06-19'],'open':[100.0],
        'high':[101.0],'low':[99.0],'close':[100.5],'volume':[50],
        'expiry':['2023-06-28'],'strike':[18800],'option_type':['CE'],'open_interest':[1000]})


def test_identical_duplicates_all_quarantined():
    df=pd.concat([fixture(),fixture()],ignore_index=True)
    result,flags=flag_sample(df)
    assert len(result)==2
    assert flags.duplicate_key.all()
    assert result.sample_quality_reasons.str.contains('duplicate_key').all()


def test_minute_timestamp_date_and_ohlc_checks():
    row=fixture()
    row['timestamp']=pd.to_datetime(['2023-06-19T04:00:01Z'])
    row.loc[0,'high']=98.0
    row.loc[0,'trading_day']='2023-06-20'
    _,flags=flag_sample(row)
    assert flags.not_minute_aligned.iloc[0]
    assert flags.invalid_ohlc.iloc[0]
    assert flags.invalid_timestamp_or_date.iloc[0]


def test_no_assumed_timezone_or_automatic_expiry_repair():
    row=fixture()
    result,flags=flag_sample(row)
    assert result.expiry.iloc[0]=='2023-06-28'
    assert not flags.any(axis=None)
    row['timestamp']=row.timestamp.dt.tz_localize(None)
    with pytest.raises(ValueError,match='timezone-aware'):
        flag_sample(row)


def test_official_comparison_keeps_exact_expiry_mismatch(tmp_path):
    import zipfile
    official=pd.DataFrame({'INSTRUMENT':['OPTIDX'],'SYMBOL':['NIFTY'],
        'EXPIRY_DT':['29-Jun-2023'],'TIMESTAMP':['19-Jun-2023'],
        'STRIKE_PR':[18800],'OPTION_TYP':['CE'],'HIGH':[101.0],'LOW':[99.0],'CONTRACTS':[1]})
    with zipfile.ZipFile(tmp_path/'day.zip','w') as z:
        z.writestr('day.csv',official.to_csv(index=False))
    result=official_comparison([fixture()],tmp_path)
    assert not result.official_exact_contract_found.iloc[0]
    assert result.expiry.iloc[0]=='2023-06-28'
    # Once a fixture explicitly agrees on identity, daily-range errors are visible.
    row=fixture();row['expiry']='2023-06-29';row.loc[0,'high']=105
    result=official_comparison([row],tmp_path)
    assert result.official_exact_contract_found.iloc[0]
    assert result.outside_official_daily_range.iloc[0]
