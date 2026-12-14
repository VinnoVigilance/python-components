-- Staging summary visibility inspection, 2026-12-05. READ ONLY.
-- Run the whole SELECT in PostgreSQL. It does not generate summaries or write rows.
-- Eight Query 6 stable article IDs; retain missing results and expose duplicates.
-- Return full body/summary cells if exporting; execution does not save a CSV.
WITH pilot(vv_media_id) AS (
    VALUES (1570460::bigint), (1440911::bigint), (1263484::bigint),
           (1499139::bigint), (1473101::bigint), (1295134::bigint),
           (1561811::bigint), (1295199::bigint)
), current_core AS (
    SELECT m.*, count(*) OVER (PARTITION BY m.vv_media_id) AS current_core_count
    FROM core.media_record m
    JOIN pilot q ON q.vv_media_id = m.vv_media_id
    WHERE m.is_current = TRUE
      AND COALESCE(UPPER(m.change_type), '') <> 'DELETED'
), active_analysis AS (
    SELECT p.*, count(*) OVER (PARTITION BY p.vv_media_id) AS active_analysis_count
    FROM core.media_record_post_process p
    JOIN pilot q ON q.vv_media_id = p.vv_media_id
    WHERE p.is_current = TRUE
)
SELECT q.vv_media_id::text AS vv_media_id,
       m.id::text AS current_media_record_id, m.version_no AS current_media_version,
       s.name AS source,
       m.media_payload #>> '{Content,Title}' AS title,
       m.media_payload -> 'URLs' AS current_article_urls,
       m.media_payload #>> '{Content,BodyText}' AS current_body,
       p.id::text AS post_process_id,
       p.media_record_id::text AS processed_media_record_id,
       p.media_version AS processed_media_version,
       original.media_payload -> 'URLs' AS processed_article_urls,
       original.media_payload #>> '{Content,BodyText}' AS processed_body,
       p.analysis_payload #>> '{summary,status}' AS summary_status,
       p.analysis_payload #>> '{summary,text}' AS summary_text,
       p.processor_manifest #>> '{summarizer,version}' AS summarizer_version,
       p.processor_manifest #> '{summarizer,flags}' AS summary_flags,
       m.current_core_count, p.active_analysis_count,
       CASE
         WHEN m.id IS NULL THEN 'NO_CURRENT_NONDELETED_ARTICLE'
         WHEN m.current_core_count <> 1 THEN 'DUPLICATE_CURRENT_ARTICLES'
         WHEN p.id IS NULL THEN 'NO_ACTIVE_ANALYSIS'
         WHEN p.active_analysis_count <> 1 THEN 'DUPLICATE_ACTIVE_ANALYSES'
         WHEN original.id IS NULL THEN 'PROCESSED_SOURCE_UNAVAILABLE'
         WHEN original.vv_media_id IS DISTINCT FROM p.vv_media_id
           OR original.version_no IS DISTINCT FROM p.media_version THEN 'INVALID_SOURCE_REFERENCE'
         WHEN (original.media_payload #>> '{Content,Title}')
                  IS DISTINCT FROM (m.media_payload #>> '{Content,Title}')
           OR (original.media_payload #>> '{Content,BodyText}')
                  IS DISTINCT FROM (m.media_payload #>> '{Content,BodyText}')
           THEN 'TITLE_OR_BODY_CHANGED_REVIEW_PROVENANCE'
         ELSE 'TITLE_AND_BODY_MATCH'
       END AS source_alignment
FROM pilot q
LEFT JOIN current_core m ON m.vv_media_id = q.vv_media_id
LEFT JOIN common.lkup_media_source s ON s.id = m.source_id
LEFT JOIN active_analysis p ON p.vv_media_id = q.vv_media_id
LEFT JOIN core.media_record original ON original.id = p.media_record_id
ORDER BY q.vv_media_id, m.id, p.id;
