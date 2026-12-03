# Acquisition retry behavior

Media publications are independent records. Watchlists represent complete lists
used for comparison with the previous list, including detecting removals. Their
publication rules must remain different.

## Existing mechanisms reused

- The job runner retries failed sources and runs pending-source passes.
- The media queue stores failed downloads, saved publications requiring processing,
  form searches, month indexes, and JSON discovery entries.
- Watchlist crawls already hold temporary detail failures until the assembled list
  is complete. API profile downloads already reuse successful profile files and
  have configurable retry rounds.

No new recovery classes, response cache, or watchlist listing checkpoint are added.

## Media listing gaps

Only media opts into `collect_artifacts(..., allow_partial=True)`. After existing
request retries fail, the collector returns successful publication files and
pending API requests containing their exact URL and parameters. A failed page
breaks the consecutive-known streak. Numbered pages and offsets can continue
without the failed response; unsupported successors cannot be guessed.

The existing media queue persists these requests as `api_page` items. Retry mode
fetches just those pages. Successful page markers clear their pending requests
only when the pipeline has recorded publication processing failures separately.
Targeted retry validates the endpoint and record extraction paths against current
configuration. Other parameter changes require reviewing existing pending work.

Numbered HTML listings similarly use `listing_page` items and the existing spider.
Their targeted replay extracts that listing and its publications, without following
its successors. The configured pagination end status remains a normal source end.

Both paths stop after `pagination.max_consecutive_failures` failures (default 3).
They do not generate an unbounded queue during an outage. A non-paginated request
needs only its own pending item.

Before discovery, the media service adds an `acquisition` item to the same queue.
This is an unfinished-work marker and original run mode, not saved page contents
or a history of downloaded records. It clears after discovery reaches its boundary
or every discovery failure has targeted pending work. Interruption or an unknown
remaining tail retains it and requires rediscovery using the original acquisition
path. That rediscovery scans past the imported prefix instead of mistaking it for
the end of the unfinished run. Normal incremental runs retain their known threshold.
Saved publication failures are also processed during this recovery.

For example, if page 101 fails and discovery continues to its normal boundary,
only page 101 remains pending. If pages 101–103 all fail, the unknown tail also
remains unfinished. Recovery may repeat earlier requests; no response cache is
maintained. Grouped listings, RSS, rendered archives, and unsupported manifest
failures likewise use rediscovery rather than claiming exact continuation.

Unexpected acquisition exceptions still propagate to the existing source retry
handler. They are not silently converted into pending HTTP failures.

## Watchlists

Watchlist listing acquisition remains complete-or-error. It does not skip failed
pages or combine old listing-page responses with a fresh acquisition. Existing
missing-detail holds and profile caches remain unchanged. The assembled list must
finish before parsing and Core comparison can publish it.

When the existing configured API total probe supplies a positive total, a shortfall
now raises before the collector returns its snapshot. This compares counts from
the current acquisition and stores no checkpoint. APIs without a known total still
rely on their existing pagination and source-specific validation. A remote list
changing during collection can cause a safe rejection and another full attempt.

## Operational limits and verification

The CSV is a pending report; JSON state is the queue. The existing job can retry
pending work before and after its main pass, including within the same run.
Permanent URL expiry and source locking are unchanged. Keep state and downloaded
files on persistent storage. Page-number and offset APIs can shift between requests;
identity deduplication handles repeats, but cannot guarantee an atomic remote list.

Unit regressions cover isolated page failure, consecutive outage, targeted replay,
publication failure after replay, interruption, preservation of reusable crawl
files, queue handoff, and watchlist completeness rejection. These checks use fake
HTTP responses and storage/database services; live source verification remains a
deployment check.
