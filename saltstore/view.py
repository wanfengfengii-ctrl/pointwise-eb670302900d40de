def latest(run, missing, capture, supplement, first, last):
    records = {entry.station: (entry, entry.station in missing, run.sealed)
               for entry in run.entries}
    for groups in (capture, supplement):
        for batch in groups:
            for entry in batch:
                records[entry.station] = (entry, False, False)
    return tuple(records[station] for station in sorted(records)
                 if (first is None or station >= first) and (last is None or station <= last))
