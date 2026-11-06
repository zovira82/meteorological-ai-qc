import pandas as pd


def temporal_split(frame, train_end, validation_end, *, embargo_hours=12):
    a, b = pd.Timestamp(train_end), pd.Timestamp(validation_end)
    if a.tzinfo is None or b.tzinfo is None or a >= b or embargo_hours < 0:
        raise ValueError("切分边界必须带时区、严格递增，隔离时长不能为负")
    a, b = a.tz_convert("UTC"), b.tz_convert("UTC")
    gap = pd.Timedelta(hours=embargo_hours)
    split = pd.Series("excluded", index=frame.index)
    split.loc[(frame.time < a-gap) & (frame.available_at < a-gap)] = "train"
    split.loc[(frame.time >= a+gap) & (frame.time < b-gap)
              & (frame.available_at < b-gap)] = "validation"
    split.loc[frame.time >= b+gap] = "test"
    # Entire event catalog groups must be contained in one partition, otherwise purge the whole event.
    if "event_id" in frame:
        valid = frame.event_id.fillna("").astype(str).ne("")
        for _, group in frame[valid].groupby("event_id"):
            memberships = split.loc[group.index]
            if memberships.nunique() != 1 or memberships.iloc[0] == "excluded":
                split.loc[group.index] = "excluded"
    if any((split == s).sum() < 24 for s in ("train", "validation", "test")):
        raise ValueError("每个分区至少需要 24 行；请调整边界或补充时间跨度")
    return split

