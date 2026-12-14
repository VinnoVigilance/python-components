-- Fresh server validation of V5.2.3 versus V5.2.4; prepared 2026-12-04.
-- Single read-only SELECT; no writes, temporary tables, functions or extensions.
-- Run the WHOLE file in your PostgreSQL SQL editor. The result is a grid,
-- not a file automatically saved on your computer.
-- Export the result grid as UTF-8 CSV with column headers and FULL body text.
-- Excludes historic title/body fingerprints including all 81 reviewed articles.
-- All lookup sources; newest 100 nondeleted current records per source.
-- General: up to 8 rows, one per source. Additional cue-selected examples:
-- up to 2 court and 2 consumption-safety rows, reported separately.
-- Cues are not truth labels. A record matching both cues can appear twice;
-- retain cohort memberships and review each unique article once.
-- Fewer than 12 rows, including zero, is valid. Do not hand-pick replacements.
-- Send the exported CSV back; do not send a screenshot or truncated preview.

WITH
params AS (
    SELECT '2026-12-04-v524-server-1'::text AS seed
),
known_title_hashes(hash) AS (
    VALUES
                ('0236766ebca07f44e71e6984cd79ae2e'),
        ('04bb8d121070d9ca871f04d257a09187'),
        ('04eeec54b02b825acf13c50446ec442e'),
        ('086af21d76855ecd00c1fb97b9098265'),
        ('08bd40c3f383bfbaf76c8cb15fc8aff7'),
        ('08e6ccf20b25f4956ed225e1f18aba9c'),
        ('09cdd27af1e9878446ff5d40038c8809'),
        ('0e48ed502dc9f1dbe4b264808d916889'),
        ('0e69476b083d2dd0602e6e95d6822ecd'),
        ('194ad044697a4a211bb641469ce103f8'),
        ('1d38858dd9a71d431330518c087b81f2'),
        ('224e27f0b00590149538a1464d6c5a23'),
        ('22feeea24c85bf8e33f6bd3df5b30afd'),
        ('26a209400569a6160d4a436da21d5e20'),
        ('2ebfe6c00fe4b82702179a0bcc560b53'),
        ('33be7277af0afcd5e18a21c473857cec'),
        ('3acdcaf39feb8b95e6ed561ab4b9aa23'),
        ('3b7a8e1d0124367d64bda3a55f0e255a'),
        ('3f805383ef32552a65783649e954b566'),
        ('4062ff635091486edcc60bfeced2caa6'),
        ('422ade9af53e96e4783b1d42a64f3244'),
        ('44908fee1083b0205c42e6daf310d154'),
        ('4a0398241aaf2b1e45549f70032481a1'),
        ('4abfe8037d1e862f9ef374ffaa18e05d'),
        ('4c1e658c6af7ba43c51681fbf754d32f'),
        ('4dd1556195faeb230b359bea95b1eab8'),
        ('4ee8b2f967e1b4a6c339645bf3025cbe'),
        ('54c66301f253205c6e5550ecfef3b0b9'),
        ('55abacb1ee414487e432b21463ac04c9'),
        ('5769ab6854176e3b26e24259a75ae010'),
        ('6260de3e21131c0a0ee89889b888a1a9'),
        ('62c81af7ae42e4f926a6b46211d965d8'),
        ('63b515c3e0c4c1da52a4a40e8f9ada1a'),
        ('67787d0e09db3f85b54205967ec1cf93'),
        ('6b78791321f1570545569f3250a6d41c'),
        ('6e0efc2fdfadd38c806718157aa414c3'),
        ('74eb38d5082f753743bb81fb57e06896'),
        ('75f0c441e3a4504fc83100f90b50d5bf'),
        ('7b588f0f2e660ba702e6e8c7afdabe41'),
        ('7c14327ac4f7c2a0cbcff1ad3d8711ad'),
        ('7d8f62df30cd917f105adc0339c514a4'),
        ('850b6d93176b7c2d0b8c0a7ee90b96d9'),
        ('877ed588ea9dc912f4333ff16ecb6780'),
        ('8a34e8144f343d9bf30fbb339c0820bf'),
        ('90e329a95c197924a96635a7a0657742'),
        ('919cfd784b1477c11687539843b1372d'),
        ('92d5b343f780325b8d147417e15b5f08'),
        ('993152513b82a4fe0505d45d5bf3facc'),
        ('9d066b05c050d853f23a84a5d245aa34'),
        ('9ddd5a39006fa0b469d11da302482006'),
        ('9e02c9e475339536c944385f41820e86'),
        ('9f871ded3dee6d14c3373adf5dd211cc'),
        ('a040bbca9e2ea588d8c365caee29fa13'),
        ('a86cea82d16e48748c7f46ae0236f167'),
        ('ab2ea5512b8e3df652a106d4fd36f23e'),
        ('abb1f3b09a29c6cee2b529d45ebaeb58'),
        ('ae1f5cc70d4f58a1603ae9173e7ec164'),
        ('b2a75b3a4a480071b1fef761175bc5b5'),
        ('b6d49b7569981cf8756af1e58759b9cb'),
        ('b79f20f63220f9d89726fa86907c3ee2'),
        ('b8d2d27ef6d1ddad86aacd68bbcc69ec'),
        ('bdfa391099094cc44cf323631183e37f'),
        ('bf5c55a4b68ed11415c916a81236ffa7'),
        ('c644bb23ca0e3bf18d48b4a9dcc10490'),
        ('cd4b1ac2c3724da4eac4a0a273b0a72b'),
        ('cfafc966b5ab624ab33881086431e785'),
        ('d3ae8565af08a1967ab3372efdb62a4b'),
        ('d76b463c0fcb4c8ded999445420b3e71'),
        ('dad9a477fd069614c4447a279f499ec5'),
        ('e2d6415945e8ffbbb1416c1ad8f4f4de'),
        ('e4f8f9423e07b98fe37ae4f860a6b18c'),
        ('e978ca7cfdd2af619e63c14ba9b6a589'),
        ('eab17b42d20ff73f36dde9aeea8e600e'),
        ('f1441331aadcae3d6dc4d2d91572184d'),
        ('f48f34a7d5abc0eae5d3e1b1b9c55b06'),
        ('f631ec413da7681f48237b9d305c6e26'),
        ('f650d24bb8d1e6e290e4c239d1251c0c')
),
known_body_hashes(hash) AS (
    VALUES
                ('020e926a20b02e32fb4e48db9405399d'),
        ('024a6e37a78a33701634faec613e1897'),
        ('0271bb1b4d13b749624cfd5a14d89267'),
        ('05acb0400609034eb161cb8f3867c71b'),
        ('083edb1e638ece007adc8095eaf64a83'),
        ('0c8d473ecf14491107127c7769682d70'),
        ('1102e71219dd9ddb86a4fa637efe1de0'),
        ('133ebfcecf995a4922b2ffa2e962a148'),
        ('140db937df831a695a030f70fe02ac63'),
        ('1666fc5247bdbd843520d6e1f6d63b91'),
        ('1a2349ce445008231dc953aadae6c944'),
        ('1a8c828fec0236fbbb1e304e40b6b4b1'),
        ('1dcd7034d67707236e994aa20c6f7452'),
        ('1ea306db7f313ba912665062c77fd81a'),
        ('21e2e0aaf7970ceb87aaa5ad0358560a'),
        ('223442cc2ccefeb2e3f66f149d7e14d1'),
        ('23064d43d0590c0c16a025c71f1929de'),
        ('263ef8c7e3271fdce6c3f714c2a6d6c7'),
        ('2715c31d486a997e8ce455fb1ee2df04'),
        ('2b2cfa659e7f1c1278ddb32edcab3066'),
        ('2bd1f35be2580a8e896a0ddd50b41d0d'),
        ('2d45863d393ebe5569b71d91b93239ad'),
        ('2f7c4af8096685ab9682268c7b3a4267'),
        ('30b4923f131b880bc17b85e51c669f96'),
        ('31313a1cc74992f90328c62fb083cd6e'),
        ('317b4017d4fe46427e65753caf9130d8'),
        ('31d9542fd9a04cf0b72eb9e5bbddd395'),
        ('326133e008fe8987c7c93645128b1cff'),
        ('33db1c73cbc412c98adf9b187d021e46'),
        ('3856c3096a5c1042adcf36d04f25f197'),
        ('39215e9024d2c88cfef35e5b270e9544'),
        ('3de844893b1ee3016a6aa49d0f414009'),
        ('3e242b946130f713a118f53c8080c810'),
        ('3e59869939ed703bd520af3e814ccdc1'),
        ('41a98b3bb47ca84864a84cadbb5aedb9'),
        ('4a8d3093484aa0143e8e190732acf312'),
        ('4cf7511712d22994c5855a73e9851c85'),
        ('5079e28e4121c638da61c3ba04b12e66'),
        ('598d7b2163414839e2863a3e0e90f0d9'),
        ('6264906b79a16268503d843168ac1cab'),
        ('63ccf2c5912e0233bbcc596742f3f779'),
        ('64876611d30208f678e56338b310eb13'),
        ('65b5e0f9d0dffe30c96135742ddbc674'),
        ('71185de00a2b1567769adcb29151b32c'),
        ('753b4671d671aa8e336a035059fc72c8'),
        ('76837f1016748e68df29a9c7e6cf8079'),
        ('781dff5b062088ddc04a183f7a2058c5'),
        ('785e4b5b6067e47647904b2e069d7e91'),
        ('7c1d96d1f6c7dd3a0f977fff240ecff4'),
        ('816836dfd63b8e41ee9fc3508118aaa8'),
        ('8897f4cbd5fcb70865d9c37122e0020d'),
        ('8af14433e051ff8fb52f00462058ed1b'),
        ('8e5208fc572e73d41bbbd488be96bc60'),
        ('8fb4a1bf38642b0f23ca21731ede225f'),
        ('9303125672864c71031886a42821bb84'),
        ('9aa6d7156008d3a32a50c52892f4c696'),
        ('9e251bef2d97ed0df04b5213fd2d784f'),
        ('a17202fa884ff710c784b1a8618bdb10'),
        ('a38021b4b7fda4c46daa54b523a06e29'),
        ('aa60bdee0d0a7f093c0d319debe1fb5f'),
        ('ab789212fb8e0c8e935e69bfb53a5269'),
        ('aed56c33a5059cd38eaf22439a68c90d'),
        ('b0f8132fa609285a12f3a63543d5ea1f'),
        ('b611a882b7e1822dabf3d53c349df874'),
        ('b63ff6bf84b5fd6c7d2a0def4bc5b5f6'),
        ('b650ce06d4ec997a8e86003c3ad5a6a9'),
        ('b873e80d7612884919cf2a9c82f9d4b4'),
        ('b89cc1d097d0a7889331057671546ad6'),
        ('ba56e439435b9ec6bbbfebf3480a5b4e'),
        ('c392b374dd5a1fcc66acf68fd6f3070a'),
        ('c3e06c6867d3b345ecd36b2607ffeb75'),
        ('c59ea1e422ded3a5c82fd6159a8053bc'),
        ('c6ab63cea489fef338df79b0f3c8d8c7'),
        ('ca94c49157543cc2e2846d8d99833c09'),
        ('cf6ad1630f41c37a5be842fb1181d0f0'),
        ('d5c7eb236340beb1e28752ec1106d1ba'),
        ('dcf91646b4a9000038266832dbd011e5'),
        ('dddc3072d66847fbabe6e0bdce0265fd'),
        ('e138beddaff280c55588bfebb64906d0'),
        ('e30d71feaeea82257dff45f267f4961b'),
        ('ee7db5966e14b2465e80ceccb00944fe'),
        ('f0b46b1cc8061412557b13ddc508a002'),
        ('f26ee78be01f8716fd6894b2ea2328d5'),
        ('fd62fd4d6c1701f7f2864f94def3d30d'),
        ('fded8ee92c7d962b67355ac8c7fe7851')
),
recent AS (
    SELECT s.name AS source,
           m.id AS media_record_id,
           m.vv_media_id,
           m.version_no,
           m.media_payload::jsonb AS payload
    FROM common.lkup_media_source AS s
    CROSS JOIN LATERAL (
        SELECT r.id, r.vv_media_id, r.version_no, r.media_payload
        FROM core.media_record AS r
        WHERE r.source_id = s.id
          AND r.is_current = TRUE
          AND COALESCE(UPPER(r.change_type), '') <> 'DELETED'
        ORDER BY r.id DESC
        LIMIT 100
    ) AS m
),
content AS (
    SELECT *,
           payload #>> '{Content,Title}' AS title,
           payload #>> '{Content,BodyText}' AS body
    FROM recent
),
normalized AS (
    SELECT *,
           btrim(regexp_replace(title, '\s+', ' ', 'g')) AS normalized_title,
           btrim(regexp_replace(body, '\s+', ' ', 'g')) AS normalized_body
    FROM content
    WHERE title IS NOT NULL AND body IS NOT NULL
      AND char_length(body) <= 140000
),
eligible AS (
    SELECT n.*,
           md5(normalized_body) AS body_md5,
           cardinality(regexp_split_to_array(normalized_body, ' ')) AS body_words
    FROM normalized AS n
    WHERE normalized_title <> '' AND normalized_body <> ''
      AND cardinality(regexp_split_to_array(normalized_body, ' ')) >= 80
      AND NOT EXISTS (
          SELECT 1 FROM known_title_hashes AS k
          WHERE k.hash = md5(lower(n.normalized_title))
      )
      AND NOT EXISTS (
          SELECT 1 FROM known_body_hashes AS k
          WHERE k.hash = md5(n.normalized_body)
      )
),
ranked AS (
    SELECT e.*,
           row_number() OVER (
               PARTITION BY source
               ORDER BY md5(p.seed || '|record|' || source || '|' || media_record_id::text),
                        media_record_id
           ) AS source_rank
    FROM eligible AS e CROSS JOIN params AS p
),
general_sample AS (
    SELECT r.*,
           md5(p.seed || '|source|' || source) AS source_selection_key,
           p.seed AS selection_seed
    FROM ranked AS r CROSS JOIN params AS p
    WHERE source_rank = 1
    ORDER BY source_selection_key, source
    LIMIT 8
),
challenge_candidates AS (
    SELECT e.*,
           c.cohort,
           p.seed AS selection_seed,
           md5(p.seed || '|' || c.cohort || '|' || e.source || '|' || e.media_record_id::text) AS source_selection_key,
           row_number() OVER (
               PARTITION BY c.cohort
               ORDER BY md5(p.seed || '|' || c.cohort || '|' || e.source || '|' || e.media_record_id::text),
                        e.media_record_id
           ) AS challenge_rank
    FROM eligible AS e CROSS JOIN params AS p
    CROSS JOIN LATERAL (
        SELECT 'court_cue'::text AS cohort
        WHERE e.body ~* '\m(WHEREFORE|ACCORDINGLY|IN[[:space:]]+VIEW[[:space:]]+OF[[:space:]]+THE[[:space:]]+FOREGOING)\M'
          AND e.body ~* '\mSO[[:space:]]+ORDERED\M'
        UNION ALL
        SELECT 'consumption_safety_cue'::text AS cohort
        WHERE e.body ~* '\m((not[[:space:]]+safe|unsafe|unfit)[[:space:]]+for[[:space:]]+(human[[:space:]]+)?consumption|(do[[:space:]]+not|should[[:space:]]+not|must[[:space:]]+not)[[:space:]]+(eat|consume)|safe[[:space:]]+for[[:space:]]+(human[[:space:]]+)?consumption[[:space:]]+(provided[[:space:]]+that|only[[:space:]]+if))\M'
    ) AS c
    WHERE NOT EXISTS (
        SELECT 1 FROM general_sample AS g
        WHERE g.media_record_id = e.media_record_id OR g.body_md5 = e.body_md5
    )
),
export_rows AS (
    SELECT media_record_id, vv_media_id, version_no, source, title, body,
           payload, body_words, body_md5, selection_seed, source_selection_key,
           'general'::text AS cohort
    FROM general_sample
    UNION ALL
    SELECT media_record_id, vv_media_id, version_no, source, title, body,
           payload, body_words, body_md5, selection_seed, source_selection_key,
           cohort
    FROM challenge_candidates
    WHERE challenge_rank <= 2
)
SELECT media_record_id::text AS media_record_id,
       vv_media_id::text AS vv_media_id,
       version_no, source, title, body,
       payload -> 'URLs' AS urls,
       payload -> 'Dates' AS dates,
       body_words,
       body_md5 AS normalized_body_md5,
       selection_seed,
       cohort
FROM export_rows
ORDER BY cohort, source_selection_key, source;
