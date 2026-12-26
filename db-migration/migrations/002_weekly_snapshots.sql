-- Weekly issues: each pick lists the days it runs, and each published run is kept whole.

-- The week starts on items.date. A pick found once can run on several days of that week.
alter table nyc_today.items add column days date[];
update nyc_today.items set days = array[date];
alter table nyc_today.items
    alter column days set not null,
    add constraint items_days_in_week check (
        cardinality(days) between 1 and 7
        and days <@ array[date, date + 1, date + 2, date + 3, date + 4, date + 5, date + 6]
    );

create table nyc_today.snapshots (
    run_id     text primary key,          -- the Boss's 'mgr-<ms>' run
    week_start date not null,             -- the first day the issue covers
    documents  jsonb not null check (jsonb_typeof(documents) = 'object'),
    publish_at timestamptz not null,      -- hidden from the public until then
    held       boolean not null default false,
    created_at timestamptz not null default now()
);

create index snapshots_publish_at_idx on nyc_today.snapshots (publish_at desc, created_at desc);
