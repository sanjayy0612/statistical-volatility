"""Fail-closed canonical row checks. Synthetic fixtures exist only in tests."""
import math
import pandas as pd

SCHEMAS = {
    'contracts': 'instrument_id underlying type strike expiry_ts listed_ts lot_size tick_size effective_from effective_to source',
    'sessions': 'session_date open_ts close_ts session_type source',
    'option_quotes': 'ts available_ts instrument_id bid ask bid_size ask_size last source',
    'future_quotes': 'ts available_ts instrument_id bid ask bid_size ask_size last source',
    'option_bars': 'bar_start bar_end available_ts instrument_id open high low close volume source',
    'future_bars': 'bar_start bar_end available_ts instrument_id open high low close volume source',
    'spot': 'ts available_ts underlying last source',
    'rates': 'effective_ts maturity_days rate source',
}
KEYS = {'contracts': ['instrument_id', 'effective_from'], 'sessions': ['session_date'],
        'rates': ['effective_ts', 'maturity_days'], 'spot': ['underlying', 'ts']}
TIME_COLS = {'ts', 'available_ts', 'bar_start', 'bar_end', 'expiry_ts', 'listed_ts',
             'effective_from', 'effective_to', 'open_ts', 'close_ts', 'effective_ts'}


def utc(value):
    try:
        t = pd.Timestamp(value)
        if pd.isna(t) or t.tzinfo is None:
            raise ValueError('Timezone required')
        return t.tz_convert('UTC')
    except (ValueError, TypeError, OverflowError):
        return pd.NaT


def validate(table, frame, max_relative_spread=0.20):
    df = frame.copy().reset_index(drop=True)
    reasons = [[] for _ in range(len(df))]

    def flag(mask, reason):
        for i, bad in enumerate(mask):
            if bad:
                reasons[i].append(reason)

    missing = set(SCHEMAS[table].split()) - set(df.columns)
    if missing:
        raise ValueError(f'{table}: missing columns {sorted(missing)}')
    for col in SCHEMAS[table].split():
        flag(df[col].isna() | df[col].astype(str).str.strip().eq(''), f'missing:{col}')
    for col in TIME_COLS & set(df.columns):
        df[col] = pd.to_datetime(df[col].map(utc), utc=True)
        flag(df[col].isna(), f'invalid_or_naive_time:{col}')
    numeric = {'bid', 'ask', 'last', 'bid_size', 'ask_size', 'open', 'high', 'low',
               'close', 'volume', 'oi', 'strike', 'lot_size', 'tick_size', 'rate', 'maturity_days'}
    for col in numeric & set(df.columns):
        df[col] = pd.to_numeric(df[col], errors='coerce')
        flag(~df[col].map(lambda x: pd.notna(x) and math.isfinite(x)), f'nonfinite:{col}')
        if col != 'rate':
            flag(df[col] < 0, f'negative:{col}')
    if 'underlying' in df:
        flag(~df.underlying.isin(['NIFTY', 'BANKNIFTY']), 'unsupported_underlying')
    if table == 'contracts':
        flag(~df.type.isin(['CE', 'PE', 'FUT']), 'invalid_contract_type')
        flag((df.type != 'FUT') & (df.strike <= 0), 'nonpositive_strike')
        flag((df.lot_size <= 0) | (df.lot_size % 1 != 0), 'invalid_lot_size')
        flag(df.tick_size <= 0, 'invalid_tick_size')
        flag((df.listed_ts >= df.expiry_ts) | (df.effective_from >= df.effective_to)
             | (df.effective_from < df.listed_ts), 'invalid_contract_interval')
        # Overlapping metadata intervals make a historical join ambiguous.
        for _, group in df.groupby('instrument_id'):
            for i, row in group.iterrows():
                overlap = (group.effective_from < row.effective_to) & (group.effective_to > row.effective_from)
                if overlap.sum() > 1:
                    reasons[i].append('overlapping_contract_intervals')
    elif table == 'sessions':
        flag(df.open_ts >= df.close_ts, 'invalid_session_interval')
        for i, row in df.iterrows():
            try:
                date = str(pd.Timestamp(row.session_date).date())
                if date != str(row.session_date):
                    raise ValueError()
                if any(str(row[c].tz_convert('Asia/Kolkata').date()) != date for c in ['open_ts', 'close_ts']):
                    raise ValueError()
            except (ValueError, AttributeError):
                reasons[i].append('invalid_session_date')
    elif table == 'rates':
        flag(df.maturity_days <= 0, 'invalid_rate_maturity')
    else:
        observation = 'bar_end' if table.endswith('bars') else 'ts'
        flag(df.available_ts < df[observation], 'available_before_observation')
        if table.endswith('quotes'):
            flag((df.bid <= 0) | (df.ask <= 0), 'zero_quote')
            flag(df.bid > df.ask, 'crossed_quote')
            flag((df.ask-df.bid) > max_relative_spread*(df.ask+df.bid)/2, 'wide_quote')
            flag((df.bid_size <= 0) | (df.ask_size <= 0), 'zero_depth')
        if table.endswith('bars'):
            flag((df.bar_end-df.bar_start) != pd.Timedelta(minutes=1), 'not_one_minute_bar')
            flag((df.high < df[['open', 'close', 'low']].max(axis=1))
                 | (df.low > df[['open', 'close', 'high']].min(axis=1)), 'invalid_ohlc')
    key = KEYS.get(table, ['instrument_id', 'bar_start' if table.endswith('bars') else 'ts'])
    flag(df.duplicated(key, keep=False), 'duplicate_key')
    order_col = 'bar_start' if table.endswith('bars') else 'ts'
    if order_col in df:
        grouping = 'instrument_id' if 'instrument_id' in df else 'underlying'
        flag(df.groupby((['_input_sha256', grouping] if '_input_sha256' in df else [grouping]), sort=False)[order_col].diff().dt.total_seconds() < 0, 'out_of_order')
    df['quality_reasons'] = [';'.join(r) for r in reasons]
    return df


def validate_relations(table, df, contracts, sessions):
    if table in ('contracts', 'sessions', 'rates'):
        return df
    result = df.copy()
    for i, row in result.iterrows():
        extra = []
        when = row['bar_start'] if table.endswith('bars') else row['ts']
        end = row['bar_end'] if table.endswith('bars') else when
        if pd.isna(when) or pd.isna(end):
            continue
        valid_sessions = sessions[(sessions.open_ts <= when) & (sessions.close_ts >= end)]
        if len(valid_sessions) != 1:
            extra.append('outside_or_missing_session')
        if 'instrument_id' in result:
            candidates = contracts[(contracts.instrument_id == row.instrument_id)
                                   & (contracts.effective_from <= when) & (when < contracts.effective_to)
                                   & (contracts.listed_ts <= when) & (end < contracts.expiry_ts)]
            expected = ['CE', 'PE'] if table.startswith('option') else ['FUT']
            if len(candidates) != 1 or not candidates.type.isin(expected).all():
                extra.append('missing_or_invalid_historical_contract')
        previous = row.quality_reasons
        result.at[i, 'quality_reasons'] = ';'.join(filter(None, [previous, *extra]))
    return result
