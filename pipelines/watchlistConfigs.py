WATCHLIST_CONFIGS = {
    "DFAT": {
        "dataset_name": "DFAT",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": ("https://www.dfat.gov.au/sites/default/files/Australian_Sanctions_Consolidated_List.xlsx"),
        "file_type": "xlsx",
        "external_id_path": "Reference",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "merge_dfat_split_records",
                "level": "dataset",
                "config": {"designations_field": "ProgrammeDesignations"},
            },
        ],
    },

    "OFAC_SDN": {
        "dataset_name": "OFAC_SDN",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": (
            "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN_ENHANCED.XML"
        ),
        "file_type": "xml",
        "root_tags": ["entity"],
        "external_id_path": "id",
        "preprocessing": [
            {
                "handler": "join_object_field_values",
                "config": {
                    "source_path": "legalAuthorities.legalAuthority",
                    "value_path": "text",
                    "target_field": "legalAuthoritiesText",
                },
            },
        ],
        "schedule": "daily",
        "versioning_strategy": "continuous",
    },

    "OFAC_NON_SDN": {
        "dataset_name": "OFAC_NON_SDN",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "url": (
            "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/CONS_ENHANCED.XML"
        ),
        "file_type": "xml",
        "root_tags": ["entity"],
        "external_id_path": "id",
        "preprocessing": [
            {
                "handler": "join_object_field_values",
                "config": {
                    "source_path": "legalAuthorities.legalAuthority",
                    "value_path": "text",
                    "target_field": "legalAuthoritiesText",
                },
            },
        ],
        "schedule": "daily",
    },

    "UKSL": {
        "dataset_name": "UKSL",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "url": (
            "https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.xml"
        ),
        "file_type": "xml",
        "root_tags": ["Designation"],
        "external_id_path": "UniqueID",
        "schedule": "daily",
    },

    "DNFBP": {
        "dataset_name": "DNFBP",
        "date_order": "MDY",
        "download_method": "Manual",
        "external_id_path": "INSTITUTION CODE",
        "versioning_strategy": "continuous",
        "local_path": (
            "data/downloads/a3923f9e-5afc-4102-9899-8fc5a8f07f41_Registered Designated Non-Financial Businesses and Professions (DNFBPs) as of 31 March 2026.pdf"
        ),
        "url": (
            "https://www.amlc.gov.ph/storage/v1/object/public/"
            "random-uploads/documents/"
            "a3923f9e-5afc-4102-9899-8fc5a8f07f41_"
            "Registered%20Designated%20Non-Financial%20"
            "Businesses%20and%20Professions%20(DNFBPs)%20"
            "as%20of%2031%20March%202026.pdf"
        ),
        "file_type": "pdf",
        "schedule": "daily",
        "preprocessing": [
            {
                "handler": "detect_entity_type",
                "level": "record",
                "config": {
                    "input_field": "INSTITUTION NAME",
                    "output_field": "entity_type",
                },
            },
        ],
    },

    "ATC_DESIGNATED_TERRORIST_INDIVIDUALS": {
        "dataset_name": "ATC_DESIGNATED_TERRORIST_INDIVIDUALS",
        "date_order": "DMY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://atc.gov.ph/individuals/",
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/"
            "atc_designated_terrorist_individuals.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 50,
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 90,
            "success_criteria": ["Designated Terrorist Individuals"],
            "actions": [
                {
                    "action": "navigate",
                    "url": "{url}"
                },
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "table.tablepress",
                    "timeout": 60
                },
                {
                    "action": "save_paginated_html",
                    "pagination_type": "next_button",
                    "content_selector": "#tablepress-33 tbody",
                    "item_selector": "#tablepress-33 tbody > tr",
                    "next_selector": "button[aria-controls='tablepress-33'].next",
                    "wait_timeout": 30,
                    "max_pages": 100,
                    "filename_pattern": "{dataset_code}_{timestamp}.html"
                }
            ],
            "validation": {
                "required_content": [
                    "Designated Terrorist",
                    "tablepress",
                    "Anti-Terrorism Council"
                ],
                "min_size_bytes": 10000
            }
        },
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_atc_unique_id",
                "level": "record",
                "config": {
                    "name_field": "list.name",
                    "resolution_field": (
                        "list.atc_resolution_no"
                    ),
                    "output_field": "unique_id",
                    "prefix": "ATC",
                },
            },
            {
                "handler": (
                    "split_atc_date_and_place_of_birth"
                ),
                "level": "record",
                "config": {
                    "input_field": (
                        "detail.date_and_place_of_birth"
                    ),
                    "date_output_field": "atc_birth_date",
                    "place_output_field": "atc_birth_place",
                },
            },
            {
                "handler": "normalize_empty_fields",
                "level": "record",
                "config": {
                    "fields": [
                        "detail.variants",
                        "detail.aliases",
                    ],
                },
            },
            {
                "handler": "extract_name_from_url",
                "level": "record",
                "config": {
                    "input_field": "detail_url",
                    "output_field": "profile_slug",
                },
            },
        ],
    },

    "ATC_DESIGNATED_TERRORIST_GROUPS": {
        "dataset_name": "ATC_DESIGNATED_TERRORIST_GROUPS",
        "date_order": "DMY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "versioning_strategy": "continuous",
        "url": "https://atc.gov.ph/groups/",
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/"
            "atc_designated_terrorist_groups.yaml"
        ),
        "external_id_path": "unique_id",
        "minimum_record_count": 25,
        "schedule": "weekly",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 90,
            "success_criteria": ["Designated Terrorist Groups"],
            "actions": [
                {
                    "action": "navigate",
                    "url": "{url}"
                },
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "table.tablepress",
                    "timeout": 60
                },
                {
                    "action": "save_paginated_html",
                    "pagination_type": "next_button",
                    "content_selector": "#tablepress-31 tbody",
                    "item_selector": "#tablepress-31 tbody > tr",
                    "next_selector": "button[aria-controls='tablepress-31'].next",
                    "wait_timeout": 30,
                    "max_pages": 100,
                    "filename_pattern": "{dataset_code}_{timestamp}.html"
                }
            ],
            "validation": {
                "required_content": [
                    "Designated Terrorist",
                    "tablepress",
                    "Anti-Terrorism Council"
                ],
                "min_size_bytes": 10000
            }
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_atc_unique_id",
                "level": "record",
                "config": {
                    "name_field": "list.name",
                    "resolution_field": (
                        "list.atc_resolution_no"
                    ),
                    "output_field": "unique_id",
                    "prefix": "ATC",
                },
            },
        ],
    },

    "EU_DESIGNATED_VESSELS": {
        "dataset_name": "EU_DESIGNATED_VESSELS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": (
            "https://dk9q89lxhn3e0.cloudfront.net/"
            "EU+designated+vessels+consolidated.xlsx"
        ),
        "file_type": "xlsx",
        "external_id_path": "IMO number",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "fix_eu_vessel_multiline_rows",
                "level": "dataset",
            },
        ],
    },

    "EU_TRAVEL_BAN": {
        "dataset_name": "EU_TRAVEL_BAN",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "url_resolver": {
            "type": "json_list_filter",
            "source_url": (
                "https://www.sanctionsmap.eu/api/v1/data"
            ),
            "list_path": "data.travelBansFiles",
            "filter_field": "mimeType",
            "filter_value": "text/xml",
            "id_field": "id",
            "sort_field": "id",
            "url_template": (
                "https://www.sanctionsmap.eu/"
                "api/v1/travelbans/file/{id}"
            ),
            "timeout": 30,
        },
        "file_type": "xml",
        "external_id_path": "logicalId",
        "root_tags": ["sanctionEntity"],
        "schedule": "daily",
        "preprocessing": [
            {
                "handler": "filter_missing_required_field",
                "level": "dataset",
                "config": {
                    "field": "logicalId",
                },
            },
        ],
    },

    "UN_SANCTIONS": {
        "dataset_name": "UN_SANCTIONS",
        "date_order": "DMY",
        "url": "https://scsanctions.un.org/resources/xml/en/consolidated.xml",
        "file_type": "xml",
        "root_tags": ["INDIVIDUAL", "ENTITY"],
        "external_id_path": "DATAID",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "schedule": "daily",
    },

    "EU_FINANCIAL_SANCTIONS": {
        "dataset_name": "EU_FINANCIAL_SANCTIONS",
        "date_order": "DMY",
        "url": "https://webgate.ec.europa.eu/fsd/fsf/public/files/xmlFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw",
        "file_type": "xml",
        "root_tags": ["sanctionEntity"],
        "external_id_path": "logicalId",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "schedule": "daily",
    },

    "SECO_SANCTIONS": {
        "dataset_name": "SECO_SANCTIONS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": (
            "https://www.sesam.search.admin.ch/sesam-search-web/pages/"
            "search.xhtml?action=generateExcelAction&lang=de"
        ),
        "file_type": "xlsx",
        "external_id_path": "SSID",
        "schedule": "daily",
        "versioning_strategy": "continuous",
    },

    "CANADA_CONSOLIDATED_SANCTIONS": {
        "dataset_name": "CANADA_CONSOLIDATED_SANCTIONS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "versioning_strategy": "continuous",
        "url": (
            "https://www.international.gc.ca/world-monde/assets/office_docs/"
            "international_relations-relations_internationales/sanctions/sema-lmes.xml"
        ),
        "file_type": "xml",
        "root_tags": ["record"],
        "external_id_path": "unique_id",
        "schedule": "daily",
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "Country-Pays",
                        "Schedule-Annexe",
                        "Item-NumeroDarticle",
                    ],
                    "output_field": "unique_id",
                    "prefix": "GAC",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Vessel",
                    "when_field": "ShipIMONumber-NumeroOMIDuNavire",
                    "when_pattern": r"^\d{7}$",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                    "when_field": "EntityOrShip-EntiteOuNavire",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
        ],
    },

    "FBI_WANTED": {
        "dataset_name": "FBI_WANTED",
        "date_order": "MDY",
        "download_method": "API",
        "url": "https://api.fbi.gov/wanted/v1/list",
        "file_type": "jsonl",
        "external_id_path": "uid",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "page",
                "page_param": "page",
                "size_param": "pageSize",
                "page_size": 50,
                "start_page": 1,
            },
            "items_path": "items",
            "write_mode": "single_jsonl",
            "throttle_delay": 0.3,
        },
    },

    "DILG_LOCAL_OFFICIALS": {
        "dataset_name": "DILG_LOCAL_OFFICIALS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": (
            r"https://region5.dilg.gov.ph/wp-content/uploads/2026/05/Masterlist-of-Local-Officials-2025-2028.pdf"
        ),
        "url_resolver": {
            "type": "link_text",
            "source_page_url": (
                "https://region5.dilg.gov.ph/lgus/"
            ),
            "value": "Masterlist of Local Officials",
        },
        "file_type": "pdf",
        "external_id_path": "unique_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "parser_config": {
            "expected_headers": [
                "REGION",
                "PROVINCE",
                "P/C/M",
                "POSITION",
                "NAME",
            ],
        },
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "REGION",
                        "PROVINCE",
                        "P/C/M",
                        "POSITION",
                        "NAME",
                    ],
                    "output_field": "unique_id",
                    "prefix": "DILG",
                },
            },
        ],
    },

    "CFTC_RED_LIST": {
        "dataset_name": "CFTC_RED_LIST",
        "date_order": "MDY",
        "download_method": "CRAWLER",
        "url": "https://www.cftc.gov/LearnAndProtect/Resources/Check/redlist.htm",
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "source_config": "config/watchlistSources/cftc_red_list.yaml",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            }
        ],
    },

    "EU_MOST_WANTED": {
        "dataset_name": "EU_MOST_WANTED",
        "date_order": "MDY",
        "download_method": "CRAWLER",
        "url": "https://eumostwanted.eu/",
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "source_config": "config/watchlistSources/eu_most_wanted.yaml",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
    },

    "CIA_WORLD_LEADERS_HISTORICAL": {
        "dataset_name": "CIA_WORLD_LEADERS_HISTORICAL",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.cia.gov/resources/world-leaders/foreign-governments/",
        "file_type": "html",
        "external_id_path": "external_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "source_config": "config/watchlistSources/cia_world_leaders.yaml",
        "bypass_config": {
            "engine": "stealth_browser",
            "headless": True,
            "timeout_seconds": 120,
            "success_criteria": ["Foreign Governments"],
            "actions": [
                {
                    "action": "execute_js",
                    "await": True,
                    "script": """(async () => {
  const sel = [...document.querySelectorAll('select')]
    .find(s => [...s.options].some(o => /^all$/i.test(o.textContent.trim())));
  if (sel) {
    const opt = [...sel.options].find(o => /^all$/i.test(o.textContent.trim()));
    const setter = Object.getOwnPropertyDescriptor(
      window.HTMLSelectElement.prototype, 'value').set;
    setter.call(sel, opt.value);
    sel.dispatchEvent(new Event('input', {bubbles: true}));
    sel.dispatchEvent(new Event('change', {bubbles: true}));
  }
  const count = () => document.querySelectorAll(
    'a.inline-link[href*="/foreign-governments/"], a.inline-link[href*="/historical-data/"]').length;
  for (let i = 0; i < 60; i++) {
    if (count() >= 190) break;
    await new Promise(r => setTimeout(r, 500));
  }
  return count();
})()""",
                },
                {"action": "wait", "type": "time", "seconds": 2},
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": ["/foreign-governments/"],
                "min_size_bytes": 10000,
            },
        },
        "preprocessing": [
            {
                "handler": "explode_nested_records",
                "level": "dataset",
                "config": {
                    "list_path": "detail.leaders",
                    "carry_fields": {
                        "detail.country": "country",
                        "detail.last_updated": "last_updated",
                        "detail.note": "note",
                    },
                },
            },
            {
                "handler": "disambiguate_duplicate_keys",
                "level": "dataset",
                "config": {
                    "key_fields": ["country", "position"],
                    "base_field": "position",
                    "tiebreak_fields": ["name"],
                    "output_field": "seat_key",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["country", "seat_key"],
                    "output_field": "external_id",
                    "prefix": "CIA-WORLD-LEADERS-HISTORICAL",
                },
            },
        ],
    },

    "GPPB_BLACKLISTED_ENTITIES": {
        "dataset_name": "GPPB_BLACKLISTED_ENTITIES",
        "date_order": "YMD",
        "download_method": "API",
        "url": "https://onlineblacklistingportal.gppb.gov.ph/obp-backend/cbr/cbr_public/",
        "file_type": "jsonl",
        "external_id_path": "unique_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "none",
            },
            "items_path": "",
            "param_variants": [
                {"category": "BLACKLISTED_ENTITIES"},
                {"category": "PERMANENT_BLACKLISTED_ENTITIES"},
                {"category": "TEMPORARY_REMOVED_BLACKLISTED_ENTITIES"},
            ],
            "write_mode": "single_jsonl",
        },
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "blacklisted_entity",
                        "procuring_entity",
                        "project",
                        "start_date",
                    ],
                    "output_field": "unique_id",
                    "prefix": "GPPB",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
        ],
    },

    "DMW_RECRUITMENT_AGENCIES": {
        "dataset_name": "DMW_RECRUITMENT_AGENCIES",
        "date_order": "YMD",
        "download_method": "API",
        "url": "https://master-api.dmw.gov.ph/api/v1/public/licensed-agencies",
        "file_type": "jsonl",
        "external_id_path": "unique_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "page",
                "page_param": "page",
                "start_page": 1,
            },
            "items_path": "data",
            "headers": {
                "x-api-key": "RTA0X0lOWFcycm9KU29WTlZxNDUzSDY5enc5OWFxY2ktWkxVdkFwZjEyMjkwNTA2MTE",
                "x-requested-with": "XMLHttpRequest",
                "referer": "https://dmw.gov.ph/",
                "origin": "https://dmw.gov.ph",
                "accept": "application/json",
                "user-agent": "Mozilla/5.0",
            },
            "throttle_delay": 0.3,
            "write_mode": "single_jsonl",
        },
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "name",
                        "address",
                        "license_status_date",
                    ],
                    "output_field": "unique_id",
                    "prefix": "DMW",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
        ],
    },

"COMELEC_2025_SENATORS": {
        "dataset_name": "COMELEC_2025_SENATORS",
        "date_order": "YMD",
        "download_method": "BYPASS",
        "url": "https://2025electionresults.comelec.gov.ph/coc-result",
        "file_type": "json",
        "items_path": "national",
        "external_id_path": "ballot_number",
        "schedule": "every_3_months",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "actions": [
                {
                    "action": "save_json",
                    "url": "https://2025electionresults.comelec.gov.ph/data/coc/0.json",
                    "filename_pattern": "{dataset_code}_{timestamp}.json",
                },
            ],
        },
        "preprocessing": [
            {
                "handler": "explode_nested_records",
                "level": "dataset",
                "config": {
                    "match_field": "contestCode",
                    "match_value": "00399000",
                    "list_path": "candidates.candidates",
                    "carry_fields": {
                        "contestCode": "contestCode",
                        "contestName": "contestName",
                        "statistic.overVotes": "overVotes",
                        "statistic.underVotes": "underVotes",
                        "statistic.validVotes": "validVotes",
                        "statistic.obtainedVotes": "obtainedVotes",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "name",
                    "pattern": (
                        r"^(?P<ballot_number>\d+)\.\s*"
                        r"(?P<name>[^(]+?)\s*"
                        r"(?:\((?P<party>[^)]*)\))?\s*$"
                    ),
                    "outputs": {
                        "ballot_number": "ballot_number",
                        "name": "name",
                        "party": "party",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "name",
                    "pattern": r"^(?P<last_name>[^,]+),\s*(?P<first_name>.+)$",
                    "outputs": {
                        "last_name": "last_name",
                        "first_name": "first_name",
                    },
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "country_code",
                    "value": "PH",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "election_year",
                    "value": "2025",
                },
            },
        ],
    },


    "US_MARSHALS_PROFILED_FUGITIVES": {
        "dataset_name": "US_MARSHALS_PROFILED_FUGITIVES",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://www.usmarshals.gov/what-we-do/"
            "fugitive-apprehension/profiled-fugitives"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "source_config": (
            "config/watchlistSources/"
            "us_marshals_profiled_fugitives.yaml"
        ),
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "source_record_id",
                        "list.name",
                        "detail.date_of_birth",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "US-MARSHALS",
                },
            },
        ],
        "bypass_config": {
            "challenge": "akamai",
            "headless": False,
            "timeout_seconds": 90,
            "success_criteria": ["Profiled Fugitives"],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "div.usms-most-wanted",
                    "timeout": 60,
                },
                {
                    "action": "save_paginated_html",
                    "page_param": "page",
                    "start_page": 0,
                    "max_pages": 40,
                    "filename_pattern": (
                        "{dataset_code}_{timestamp}.html"
                    ),
                },
            ],
            "validation": {
                "required_content": [
                    "usms-most-wanted",
                    "Learn more",
                ],
                "min_size_bytes": 10000,
            },
        },
    },

    "US_STATE_FTO": {
        "dataset_name": "US_STATE_FTO",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.state.gov/foreign-terrorist-organizations/",
        "file_type": "html",
        "bypass_config": {
            "engine": "stealth_browser",
            "navigation_mode": "uc_open",
            "headless": False,
            "timeout_seconds": 120,
            "success_criteria": [
                "Designated Foreign Terrorist Organizations",
            ],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "table tbody tr td",
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": [
                    "Designated Foreign Terrorist Organizations",
                    "<table",
                ],
            },
        },
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "source_config": "config/watchlistSources/us_state_fto.yaml",
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name"],
                    "output_field": "source_record_id",
                    "prefix": "US_STATE_FTO",
                },
            },
        ],
    },

    "US_STATE_TERRORIST_EXCLUSION": {
        "dataset_name": "US_STATE_TERRORIST_EXCLUSION",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://www.state.gov/terrorist-exclusion-list/"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "every_3_months",
        "versioning_strategy": "continuous",
        "source_config": (
            "config/watchlistSources/"
            "us_state_terrorist_exclusion.yaml"
        ),
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "list.name",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "US-STATE-TEL",
                },
            },
        ],
        "bypass_config": {
            "challenge": "akamai",
            "headless": False,
            "timeout_seconds": 90,
            "success_criteria": [
                "Terrorist Exclusion List Designees",
            ],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "div.entry-content",
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": (
                        "{dataset_code}_{timestamp}.html"
                    ),
                },
            ],
            "validation": {
                "required_content": [
                    "Terrorist Exclusion List Designees",
                    "Delisted",
                ],
                "min_size_bytes": 10000,
            },
        },
    },

    "NCA_MOST_WANTED": {
        "dataset_name": "NCA_MOST_WANTED",
        "date_order": "YMD",
        "download_method": "CRAWLER",
        "url": (
            "https://www.nationalcrimeagency.gov.uk/most-wanted-search"
            "?view=search&layout=mostwanted&area=mostwanted"
            "&menuarea=mostwanted"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "source_config": "config/watchlistSources/nca_most_wanted.yaml",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "list.name",
                        "detail.crime",
                        "detail.date_of_incident",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "NCA",
                },
            },
        ],
    },

    "WORLD_BANK_DEBARRED": {
        "dataset_name": "WORLD_BANK_DEBARRED",
        "date_order": "YMD",
        "download_method": "API",
        "url": (
            "https://apigwext.worldbank.org/dvsvc/v1.0/json/"
            "APPLICATION/ADOBE_EXPRNCE_MGR/FIRM/SANCTIONED_FIRM"
        ),
        "file_type": "jsonl",
        "external_id_path": "SUPP_ID",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "none",
            },
            "items_path": "response.ZPROCSUPP",
            "headers": {
                "apikey": "z9duUaFUiEUYSHs97CU38fcZO7ipOPvm",
            },
            "write_mode": "single_jsonl",
        },
        "preprocessing": [
        {
            "handler": "detect_entity_type",
            "level": "record",
            "config": {"input_field": "SUPP_NAME", "output_field": "entity_type"},
        },
        {
            "handler": "split_field_regex",
            "level": "record",
            "config": {
                "input_field": "ADD_SUPP_INFO",
                "pattern": r".*Reg\.?\s*No[.:\s]+(?P<reg>[A-Za-z0-9./-]+)",
                "outputs": {"reg": "wb_reg_no"},
            },
        },
        {
            "handler": "split_field_regex",
            "level": "record",
            "config": {
                "input_field": "ADD_SUPP_INFO",
                "pattern": r".*(?:f/?k/?a|formerly known as|FKA)[\s:]*(?P<fka>[^)*]+)",
                "outputs": {"fka": "wb_fka"},
            },
        },
        {
            "handler": "split_field_regex",
            "level": "record",
            "config": {
                "input_field": "ADD_SUPP_INFO",
                "pattern": r".*(?:a/?k/?a|also known as|d/?b/?a|doing business as|now known as)[\s:]*(?P<aka>[^)*]+)",
                "outputs": {"aka": "wb_aka"},
            },
        },
        {
            "handler": "split_field_regex",
            "level": "record",
            "config": {
                "input_field": "ADD_SUPP_INFO",
                "pattern": r".*?(?P<script>[\u4e00-\u9fff\u0400-\u04ff][\u4e00-\u9fff\u0400-\u04ff\s,\u3000()（）]*[\u4e00-\u9fff\u0400-\u04ff])",
                "outputs": {"script": "wb_orig_script"},
            },
        },
        {
            "handler": "split_field_regex",
            "level": "record",
            "config": {
                "input_field": "ADD_SUPP_INFO",
                "pattern": r"(?P<note>.*?)\s*(?:\*\d+)?\s*$",
                "outputs": {"note": "wb_add_note"},
            },
        },
    ],
    },

    "WORLD_BANK_OTHER_SANCTIONS": {
        "dataset_name": "WORLD_BANK_OTHER_SANCTIONS",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://www.worldbank.org/en/projects-operations/"
            "procurement/debarred-firms"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "source_config": (
            "config/watchlistSources/world_bank_other_sanctions.yaml"
        ),
        "preprocessing": [
            {
                "handler": "resolve_reference",
                "level": "record",
                "config": {
                    "key_field": "list.name_raw",
                    "key_pattern": r"\*(\d+)",
                    "list_field": "list.footnotes",
                    "item_key": "text",
                    "item_pattern": r"\*(\d+)",
                    "outputs": {
                        "text": "wb_footnote_text",
                        "pdf_urls": "wb_footnote_pdfs",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.date_of_sanction",
                    "pattern": r"(?P<from>.+?)\s*[-–—]\s*(?P<to>.+)$",
                    "outputs": {"from": "wb_sanction_from", "to": "wb_sanction_to"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.date_of_sanction",
                    "pattern": r"(?i)^(?P<period>ongoing)$",
                    "outputs": {"period": "wb_sanction_period"},
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name_raw"],
                    "output_field": "source_record_id",
                    "prefix": "WORLD-BANK-OTHER-SANCTIONS",
                },
            },
        ],
    },

    "ADB_DEBARMENT_SUSPENSION": {
        "dataset_name": "ADB_DEBARMENT_SUSPENSION",
        "date_order": "YMD",
        "download_method": "API",
        "url": "https://apim.adb.org/sanctions/lists/v1/published-list",
        "file_type": "jsonl",
        "external_id_path": "id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "offset",
                "offset_param": "offset",
                "size_param": "size",
                "page_size": 100,
                "start_page": 0,
            },
            "items_path": "data",
            "params": {
                "sortField": "Name",
                "isAscending": True,
            },
            "dedup_path": "id",
            "write_mode": "single_jsonl",
        },
    },

    "AFDB_DEBARRED_ENTITIES": {
        "dataset_name": "AFDB_DEBARRED_ENTITIES",
        "date_order": "YMD",
        "download_method": "BYPASS",
        "url": "https://www.afdb.org/en/debarred-entities-json-feed",
        "file_type": "json",
        "external_id_path": "unique_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "actions": [
                {
                    "action": "save_json",
                    "url": "https://www.afdb.org/en/debarred-entities-json-feed",
                    "filename_pattern": "{dataset_code}_{timestamp}.json",
                },
            ],
        },
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["Name", "Nationality", "From", "Basis"],
                    "output_field": "unique_id",
                    "prefix": "AFDB",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "Name",
                    "pattern": (
                        r"(?is)^(?P<primary_name>.+?)\s*"
                        r"(?P<alias_blob>,?\s*\(?\s*"
                        r"(?:(?:also|formerly|previously)\s+known\s+as"
                        r"|(?:also\s+)?doing\s+business\s+as"
                        r"|formerly(?:\s+operating\s+as)?"
                        r"|\baka\b|\bfka\b)(?!\w).*)?$"
                    ),
                    "outputs": {
                        "primary_name": "primary_name",
                        "alias_blob": "alias_blob",
                    },
                },
            },
        ],
    },

    "HKPF_WANTED_PERSONS_NATIONAL_SECURITY": {
        "dataset_name": "HKPF_WANTED_PERSONS_NATIONAL_SECURITY",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": "https://www.police.gov.hk/info/appeals_public/nsc/en.xml",
        "file_type": "xml",
        "root_tags": ["case"],
        "external_id_path": "id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "item.img",
                    "pattern": r"(?s)^(?P<path>.+)$",
                    "outputs": {"path": "photo_path"},
                },
            },
            {
                "handler": "build_url_from_template",
                "level": "record",
                "config": {
                    "output_field": "photo_url",
                    "template": "https://www.police.gov.hk{photo_path}",
                },
            },
            {
                "handler": "build_url_from_template",
                "level": "record",
                "config": {
                    "output_field": "profile_url",
                    "template": "https://www.police.gov.hk/ppp_en/06_appeals_public/nsc/{url}",
                },
            },
        ],
    },

    "HKPF_WANTED_PERSONS_WITH_REWARD_NOTICES": {
        "dataset_name": "HKPF_WANTED_PERSONS_WITH_REWARD_NOTICES",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "url": "https://www.police.gov.hk/info/appeals_public/wanted_persons/w_en.xml",
        "file_type": "xml",
        "root_tags": ["case"],
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "expand_regex_records",
                "level": "dataset",
                "config": {
                    "input_field": "other",
                    "pattern": (
                        r"(?i)(?P<person_text>(?:Wanted Person(?:\s*\(\d+\)|\s+No\.\s*\d+)?"
                        r"\s*:\s*(?:Male\s+)?|A\s+(?:Chinese\s+)?male\s+)"
                        r"(?P<person_name>[^,;<\r\n]+),[^<]*)"
                    ),
                    "reference_field": "item",
                    "reference_key": "name",
                    "match_key": "person_name",
                    "boundary_pattern": (
                        r"(?i)(?:Wanted Person(?:\s*\(\d+\)|\s+No\.\s*\d+)?"
                        r"\s*:\s*(?:Male\s+)?|A\s+(?:Chinese\s+)?male\s+)"
                    ),
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["id", "person_name"],
                    "output_field": "source_record_id",
                    "prefix": "HKPF",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "resolve_reference",
                "level": "record",
                "config": {
                    "key_field": "person_name",
                    "list_field": "item",
                    "item_key": "name",
                    "outputs": {"img": "photo_path", "nameDesc": "person_label"},
                },
            },
            {
                "handler": "build_url_from_template",
                "level": "record",
                "config": {
                    "output_field": "profile_url",
                    "template": "https://www.police.gov.hk/ppp_en/06_appeals_public/wanted/{url}",
                },
            },
            {
                "handler": "build_url_from_template",
                "level": "record",
                "config": {
                    "when_field": "photo_path",
                    "output_field": "photo_url",
                    "template": "https://www.police.gov.hk{photo_path}",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "person_text",
                    "pattern": r"(?is).*?(?:born\s+(?:on|in)|Date of Birth)\s+(?P<dob>\d{1,2}\s+[A-Za-z]+\s+\d{4}|[A-Za-z]+\s+\d{4})",
                    "outputs": {"dob": "birth_date_raw"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "person_text",
                    "pattern": r"(?is).*?\balias\s+(?P<aliases>[^,<]+)",
                    "outputs": {"aliases": "aliases_raw"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "person_text",
                    "pattern": r"(?is).*?(?:Hong Kong Identity Card|HK Identity Card|HKID)\s+No\.?\s*:?\s*(?P<number>[^,<]+)",
                    "outputs": {"number": "identity_card_raw"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "person_text",
                    "pattern": r"(?is).*?\babout\s+(?P<height>\d+(?:\.\d+)?m)\s+tall",
                    "outputs": {"height": "height_raw"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "reward",
                    "pattern": r"(?i).*?(?P<amount>HK(?:D)?\$\s*[\d,]+(?:\.\d{2})?)",
                    "outputs": {"amount": "reward_amount"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "other",
                    "pattern": r"(?is).*?Case Reference:\s*(?P<reference>[^<\r\n]+)",
                    "outputs": {"reference": "case_reference"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "other",
                    "pattern": r"(?is).*?(?P<notice>Reward No\.\s*\d+\s+of\s+\d{4}(?:\s*\(Renewal\))?)",
                    "outputs": {"notice": "reward_notice"},
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "other",
                    "pattern": r"(?is).*?Date of Expiry:\s*(?P<expiry>\d{4}-\d{2}-\d{2})",
                    "outputs": {"expiry": "reward_expiry_raw"},
                },
            },
        ],
    },

    "INTERPOL_UNSC_SPECIAL_NOTICES": {
        "dataset_name": "INTERPOL_UNSC_SPECIAL_NOTICES",
        "date_order": "YMD",
        "download_method": "API",
        "url": "https://ws-public.interpol.int/notices/v1/un/persons",
        "file_type": "jsonl",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "enrich_from_attachment",
                "level": "record",
                "relative_path_fields": ["attachments_dir"],
                "config": {
                    "attachments_dir": "attachments/members",
                    "key_field": "entity_id",
                },
            },
        ],
        "api_config": {
            "transport": "browser",
            "bypass_config": {
                "headless": False,
                "warmup_url": "https://www.interpol.int/How-we-work/Notices/View-UN-Notices-Individuals",
                "timeout_seconds": 90,
                "min_request_interval": 0.3,
            },
            "endpoints": [
                {
                    "url": "https://ws-public.interpol.int/notices/v1/un/persons",
                    "record_fields": {"record_type": "Individual"},
                },
                {
                    "url": "https://ws-public.interpol.int/notices/v1/un/entities",
                    "record_fields": {"record_type": "Entity"},
                },
            ],
            "pagination": {
                "type": "page",
                "page_param": "page",
                "size_param": "resultPerPage",
                "page_size": 160,
                "start_page": 1,
            },
            "faceting": {
                "enabled": True,
                "cap": 160,
                "total_path": "total",
                "facets": [
                    {
                        "type": "enum",
                        "param": "unResolution",
                        "values": [
                            "1267", "1533", "1591", "1970", "1988", "2048",
                            "2127", "2140", "2206", "2653", "2713", "751",
                        ],
                    },
                    {
                        "type": "enum",
                        "param": "unReference",
                        "values": list("0123456789"),
                        "disjoint": False,
                    },
                ],
            },
            "items_path": "_embedded.notices",
            "detail": {"url_path": "_links.self.href"},
            "record_shape": {"id_path": "entity_id"},
            "dedup_path": "source_record_id",
            "throttle_delay": 0.3,
            "write_mode": "list_detail",
        },
    },

     "INTERPOL_RED_NOTICES": {
        "dataset_name": "INTERPOL_RED_NOTICES",
            "date_order": "DMY",
            "download_method": "API",
            "url": "https://ws-public.interpol.int/notices/v1/red",
            "file_type": "jsonl",
            "external_id_path": "source_record_id",
            "schedule": "weekly",
            "versioning_strategy": "continuous",
            "preprocessing": [
                {
                    "handler": "enrich_from_attachment",
                    "level": "record",
                    "relative_path_fields": ["attachments_dir"],
                    "config": {
                        "attachments_dir": "attachments/members",
                        "key_field": "entity_id",
                    },
                },
                {
                    "handler": "generate_composite_id",
                    "level": "record",
                    "config": {
                        "fields": [
                            "source_record_id",
                            "list.name",
                            "list.forename",
                            "detail.date_of_birth",
                        ],
                        "output_field": "source_record_id",
                        "prefix": "INTERPOL",
                    },
                },
            ],
            "api_config": {
                "transport": "browser",
                "bypass_config": {
                    "headless": False,
                    "warmup_url": "https://www.interpol.int/How-we-work/Notices/Red-Notices/View-Red-Notices",
                    "timeout_seconds": 90,
                    "min_request_interval": 0.2,
                    "fetch_retries": 6,
                    "fetch_retry_delay": 1.0,
                    "fetch_backoff": 2.0,
                    "fetch_max_delay": 30.0,
                },
                "pagination": {
                    "type": "page",
                    "page_param": "page",
                    "size_param": "resultPerPage",
                    "page_size": 160,
                    "start_page": 1,
                },
                "faceting": {
                    "enabled": True,
                    "cap": 160,
                    "total_path": "total",
                    "facets": [
                        {"type": "enum", "param": "sexId", "values": ["M", "F", "U"]},
                        {
                            "type": "range",
                            "min_param": "ageMin",
                            "max_param": "ageMax",
                            "low": 0,
                            "high": 120,
                        },
                        {"type": "substring", "param": "name", "max_depth": 1},
                        {"type": "substring", "param": "forename", "max_depth": 1},
                        {
                            "type": "enum",
                            "param": "arrestWarrantCountryId",
                            "values_ref": "country_codes",
                            "disjoint": False,
                        },
                        {
                            "type": "enum",
                            "param": "nationality",
                            "values_ref": "country_codes",
                            "disjoint": False,
                            "complete": False,
                        },
                    ],
                },
                "items_path": "_embedded.notices",
                "detail": {"url_path": "_links.self.href"},
                "record_shape": {"id_path": "entity_id"},
                "dedup_path": "source_record_id",
                "throttle_delay": 0.3,
                "write_mode": "list_detail",
                "max_missing_percent": 1,
            },
        },

    "PH_HOUSE_MEMBERS": {
        "dataset_name": "PH_HOUSE_MEMBERS",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://www.congress.gov.ph/"
            "house-members"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "source_config": (
            "config/watchlistSources/"
            "ph_house_members.yaml"
        ),
        "minimum_record_count": 250,
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "success_criteria": [
                "House Members",
            ],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": (
                        "a[href*='/house-members/view/']"
                    ),
                    "timeout": 90,
                },
                {
                    "action": "save_html",
                    "filename_pattern": (
                        "{dataset_code}_"
                        "{timestamp}.html"
                    ),
                },
            ],
            "validation": {
                "required_content": [
                    "Full Name",
                    "Representing",
                    "/house-members/view/",
                ],
                "min_size_bytes": 10000,
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": (
                        "jurisdiction_country"
                    ),
                    "value": "Philippines",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": (
                        "jurisdiction_code"
                    ),
                    "value": "PH",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "congress",
                    "value": "20th Congress",
                },
            },
            {
                "handler": "build_url_from_template",
                "level": "record",
                "config": {
                    "output_field": "source_url",
                    "template": (
                        "https://www.congress.gov.ph/"
                        "house-members/view/"
                        "{source_record_id}"
                    ),
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.full_name",
                    "pattern": r'^(?P<last_name>[^,]+),(?P<_pre>[^"]*)("(?P<nickname>[^"]+)")?.*$',
                    "outputs": {
                        "last_name": "last_name",
                        "nickname": "nickname",
                    },
                },
            },
        ],
    },

    "BIS_DPL": {
        "dataset_name": "BIS_DPL",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "url": (
            "https://www.bis.gov/licensing/"
            "end-user-guidance/denied-persons-list-dpl"
        ),
        "url_resolver": {
            "type": "link_text",
            "source_page_url": (
                "https://www.bis.gov/licensing/"
                "end-user-guidance/denied-persons-list-dpl"
            ),
            "value": "Export as CSV",
        },
        "file_type": "csv",
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "Name_and_Address",
                        "Effective_Date",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "BIS-DPL",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "Name_and_Address",
                    "pattern": (
                        r"(?i)^(?P<name>[^,]+"
                        r"(?:,\s*(?:"
                        r"INC(?:ORPORATED)?\.?|"
                        r"CORP(?:ORATION)?\.?|"
                        r"CO\.?|LTD\.?|LIMITED|"
                        r"LLC|L\.L\.C\.|"
                        r"JR\.?|SR\.?|"
                        r"(?:II|III|IV|V|VI)\.?"
                        r"))*"
                        r")\s*,\s*(?P<full_address>.*)$"
                    ),
                    "outputs": {
                        "name": "name",
                        "full_address": "full_address",
                    },
                },
            },
            {
                "handler": "detect_entity_type",
                "level": "record",
                "config": {
                    "input_field": "name",
                    "output_field": "entity_type",
                },
            },

            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                    "overwrite": True,
                    "when_field": "name",
                    "when_pattern": (
                        r"(?i)^\s*AVIASTAR\s*-\s*TU\s*$"
                    ),
                },
            },
        ],
    },

    "BIS_UNVERIFIED_LIST": {
        "dataset_name": "BIS_UNVERIFIED_LIST",
        "download_method": "HTTPS",
        "date_order": "MDY",
        "url": (
            "https://media.bis.gov/sites/default/files/"
            "documents/unverified-list.csv"
        ),
        "file_type": "csv",
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["COUNTRY", "NAME", "ADDRESS"],
                    "output_field": "source_record_id",
                    "prefix": "BIS_UNVERIFIED_LIST",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                    "overwrite": True,
                },
            },
        ],
    },

    "BIS_MILITARY_END_USER_LIST": {
        "dataset_name": "BIS_MILITARY_END_USER_LIST",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "url": (
            "https://media.bis.gov/sites/default/files/"
            "documents/military-end-user-list.csv"
        ),
        "file_type": "csv",
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "Country",
                        "Name",
                        "Effective Date",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "BIS_MILITARY_END_USER_LIST",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                    "overwrite": True,
                },
            },
        ],
    },

    "EBRD_INELIGIBLE_ENTITIES": {
        "dataset_name": "EBRD_INELIGIBLE_ENTITIES",
        "date_order": "DMY",
        "download_method": "API",
        "url": "https://www.ebrd.com/bin/ebrd_dxp/filterlistservlet",
        "file_type": "jsonl",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "api_config": {
            "pagination": {
                "type": "page",
                "page_param": "currentPage",
                "start_page": 1,
            },
            "items_path": "searchResult",
            "params": {
                "parentPath": (
                    "/content/dam/ebrd_dxp/content-fragments/occo/"
                    "ineligible-entities"
                ),
                "secondParentPath": "",
                "cardType": "iecard",
                "searchKey": "",
                "eventSort": "",
                "sortBy": "",
                "filters": "",
                "countryFilters": "",
                "sectorFilters": "",
                "topicFilters": "",
                "statusFilters": "",
                "noticeTypeFilters": "",
                "pageTypeFilters": "",
                "startDate": "",
                "endDate": "",
                "IsLoggedIn": "false",
                "isAlumni": "false",
                "isBeeps": "false",
            },
            "headers": {
                "x-requested-with": "XMLHttpRequest",
                "accept": "application/json",
                "user-agent": "Mozilla/5.0",
            },
            "throttle_delay": 0.3,
            "write_mode": "single_jsonl",
        },
        "preprocessing": [
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "title",
                        "nationality",
                        "address",
                        "originatingInstitution",
                        "ineligibleFromDate",
                        "ineligibleUntilDate",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "EBRD",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "title",
                    "pattern": (
                        r"(?is)^(?P<primary_name>.+?)\s*"
                        r"(?P<alias_blob>,?\s*\(?\s*"
                        r"(?:(?:also|formerly|previously|now)\s+known\s+as"
                        r"|(?:may\s+)?(?:also\s+)?(?:be\s+)?"
                        r"doing\s+business\s+(?:as|under)"
                        r"|formerly(?:\s+operating\s+as)?"
                        r"|\baka\b|\bf/k/a)(?!\w).*)?$"
                    ),
                    "outputs": {
                        "primary_name": "primary_name",
                        "alias_blob": "alias_blob",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "subtitle",
                    "pattern": (
                        r"(?is)^\s*(?:(?P<sub_alias_blob>\(?\s*"
                        r"(?:also|formerly|previously|now)\s+known\s+as\b.*)"
                        r"|\(?\s*(?P<native_name>.*?)\s*\)?)\s*$"
                    ),
                    "outputs": {
                        "sub_alias_blob": "sub_alias_blob",
                        "native_name": "native_name",
                    },
                },
            },
        ],
    },

    "UN_DESIGNATED_VESSELS": {
        "dataset_name": "UN_DESIGNATED_VESSELS",
        "date_order": "DMY",
        "download_method": "BYPASS",
        "url": (
            "https://main.un.org/securitycouncil/en/"
            "sanctions/1718/materials/"
            "1718-Designated-Vessels-List"
        ),
        "file_type": "pdf",
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",

        "bypass_config": {
            "engine": "stealth_browser",
            "headless": False,
            "timeout_seconds": 90,
            "success_criteria": [
                "1718 Designated Vessels List",
            ],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": (
                        "a[href*="
                        "'1718_designated_vessels_list_final.pdf']"
                    ),
                    "timeout": 60,
                },
                {
                    "action": "save_pdf",
                    "url": (
                        "https://main.un.org/securitycouncil/"
                        "sites/default/files/"
                        "1718_designated_vessels_list_final.pdf"
                    ),
                    "filename_pattern": (
                        "{dataset_code}_{timestamp}.pdf"
                    ),
                    "timeout_seconds": 60,
                    "max_size_bytes": 10_000_000,
                },
            ],
            "validation": {
                "min_size_bytes": 10_000,
            },
        },

        "parser_config": {
            "expected_headers": [
                "Vessel Name",
                "IMO number",
            ],
            "column_names": [
                "RecordNumber",
                "VesselNameOrDetailLabel",
                "DetailValue",
                "IMOAndMMSI",
                "DesignationDate",
                "Measure_1718_8d_2270_12",
                "Measure_2321_12a",
                "Measure_2321_12d",
                "Measure_2371_6_2375_6",
                "Measure_OMM_EconomicResources",
            ],
        },

        "preprocessing": [
            {
                "handler": "merge_un_designated_vessel_rows",
                "level": "dataset",
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Vessel",
                },
            },
        ],
    },

    "IDB_SANCTIONED_ENTITIES": {
        "dataset_name": "IDB_SANCTIONED_ENTITIES",
        "date_order": "YMD",
        "download_method": "API",
        "url": "https://data.iadb.org/api/action/datastore_search",
        "file_type": "jsonl",
        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",

        "api_config": {
            "pagination": {
                "type": "offset",
                "offset_param": "offset",
                "size_param": "limit",
                "page_size": 500,
                "start_page": 0,
            },
            "items_path": "result.records",
            "params": {
                "resource_id": "cd0bd9ac-18c6-44bc-8592-9be468c2efd9",
                "sort": "_id asc",
            },
            "dedup_path": "_id",
            "write_mode": "single_jsonl",
        },

       "preprocessing": [
    {
        "handler": "generate_composite_id",
        "level": "record",
        "config": {
            "fields": [
                "Title",
                "Entity",
                "Nationality",
                "Country",
                "From",
                "Source",
            ],
            "output_field": "source_record_id",
            "prefix": "IDB",
        },
    },
],
    },
    "SC_PH_INCUMBENT_JUSTICES": {
        "dataset_name": "SC_PH_INCUMBENT_JUSTICES",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://sc.judiciary.gov.ph/incumbent-justices/"
        ),
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/"
            "sc_ph_incumbent_justices.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 10,
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "engine": "stealth_browser",
            "navigation_mode": "uc_open",
            "headless": False,
            "timeout_seconds": 120,
            "success_criteria": [
                "Incumbent Justices",
            ],
            "actions": [
                {
                    "action": "collect_popup_profiles",
                    "link_selector": (
                        "article a[href*='elementor-action']"
                        "[href*='popup']"
                    ),
                    "key_attribute": "href",
                    "click_mode": "javascript",
                    "profile_selector": (
                        "div[data-elementor-type='popup']"
                    ),
                    "close_selector": ".dialog-close-button",
                    "required_selectors": [
                        "h2",
                        ".elementor-widget-text-editor",
                        "img[src^='https://']",
                    ],
                    "container_id": "sc-ph-collected-profiles",
                    # Collect every popup currently published on the page.
                    "minimum_count": 1,
                    "minimum_text_length": 100,
                    "timeout_per_profile": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": (
                        "{dataset_code}_{timestamp}.html"
                    ),
                },
            ],
            "validation": {
                "required_content": [
                    "Incumbent Justices",
                    'id="sc-ph-collected-profiles"',
                    'data-collection-complete="true"',
                ],
                "min_size_bytes": 50000,
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.name_raw",
                    "pattern": (
                        r"^(?P<title>Chief Justice|Justice)"
                        r"\s+(?P<name>.+)$"
                    ),
                    "outputs": {
                        "title": "position_title",
                        "name": "primary_name",
                    },
                },
            },
                        {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["primary_name"],
                    "output_field": "source_record_id",
                    "prefix": "SC-PH-JUSTICE",
                },
            },
                        {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "jurisdiction_country",
                    "value": "Philippines",
                },
            },
            
        ],
    },

    "SEC_US_PAUSE": {
        "dataset_name": "SEC_US_PAUSE",
        "date_order": "MDY",
        "download_method": "CRAWLER",
        "url": (
            "https://www.sec.gov/enforcement-litigation/"
            "public-alerts-unregistered-soliciting-entities"
        ),
        "file_type": "html",
        "external_id_path": "source_record_id",
        "source_config": (
            "config/watchlistSources/sec_us_pause.yaml"
        ),
        "minimum_record_count": 1000,
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["detail_url"],
                    "output_field": "source_record_id",
                    "prefix": "SEC-US-PAUSE",
                },
            },
        ],
    },


    "BSP_SENIOR_OFFICIALS": {
        "dataset_name": "BSP_SENIOR_OFFICIALS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "download_headers": {
            "User-Agent": "python-requests/2.34.2",
        },
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": (
            "https://www.bsp.gov.ph/Pages/AboutTheBank/WhoWeAre/"
            "OrganizationAndGovernance/GovernanceOfTheBank.aspx"
        ),
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/bsp_senior_officials.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 20,
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name"],
                    "output_field": "source_record_id",
                    "prefix": "BSP-SENIOR-OFFICIAL",
                },
            },
        ],
    },

    "CRIMESTOPPERS_UK_MOST_WANTED": {
        "dataset_name": "CRIMESTOPPERS_UK_MOST_WANTED",
        "download_method": "CRAWLER",
        "url": (
            "https://crimestoppers-uk.org/"
            "give-information/most-wanted"
        ),
        "file_type": "html",
        "date_order": "DMY",
        "external_id_path": "source_record_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "source_config": (
            "config/watchlistSources/"
            "crimestoppers_uk_most_wanted.yaml"
        ),
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
        ],
    },
    
    "PDEA_MOST_WANTED": {
        "dataset_name": "PDEA_MOST_WANTED",
        "download_method": "BYPASS",
        "url": "https://pdea.gov.ph/most-wanted/",
        "file_type": "image",
        "date_order": "DMY",
        "external_id_path": "unique_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "minimum_record_count": 16,

        "parser": {
            "mode": "ocr",
            "layout_path": "config/ocrLayouts/pdea_most_wanted.json",
        },

        "bypass_config": {
            "engine": "stealth_browser",
            "challenge": "cloudflare",
            "navigation_mode": "safe_get",
            "headless": False,
            "timeout_seconds": 120,
            "success_criteria": [
                "Most Wanted",
            ],
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": (
                        "article#post-377 .entry-content "
                        "img[alt='Most Wanted']"
                    ),
                    "timeout": 90,
                },
                {
                    "action": "save_image",
                    "image": {
                        "selector_type": "xpath",
                        "selector": (
                            "//article[@id='post-377']"
                            "//div[contains("
                            "concat(' ', normalize-space(@class), ' '),"
                            " ' entry-content ')]"
                            "//img[@alt='Most Wanted']"
                        ),
                        "prefer": "largest_srcset",
                    },
                    "timeout_seconds": 45,
                    "max_size_bytes": 10_000_000,
                    "max_pixels": 40_000_000,
                    "min_width": 1000,
                    "min_height": 800,
                    "allowed_formats": [
                        "JPEG",
                        "PNG",
                        "WEBP",
                    ],
                },
            ],
            "validation": {
                "min_size_bytes": 100_000,
            },
        },

        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                    "overwrite": True,
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["primary_name"],
                    "output_field": "unique_id",
                    "prefix": "PDEA-MOST-WANTED",
                },
            },
        ],

        "attachments": [
            {
                "scope": "list",
                "local_files": [
                    "{source_stem}.source.html",
                    "{source_stem}.manifest.json",
                ],
                "required": True,
                "source_url": "https://pdea.gov.ph/most-wanted/",
            },
        ],
    },

    "PNP_MOST_WANTED_WITH_REWARDS_CRIMINALITY_2022": {
        "dataset_name": "PNP_MOST_WANTED_WITH_REWARDS_CRIMINALITY_2022",
        "download_method": "BYPASS",
        "url": (
            "https://www.spd.ncrpo.pnp.gov.ph/wp-content/uploads/2024/02/"
            "AsOfOct13_MWPs-with-Reward-criminality_1665621706.pdf"
        ),
        "file_type": "pdf",
        "date_order": "DMY",
        "external_id_path": "unique_id",
        "schedule": "every_12_months",
        "versioning_strategy": "continuous",
        "minimum_record_count": 840,
        "bypass_config": {
            "engine": "stealth_browser",
            "navigation_mode": "safe_get",
            "headless": False,
            "timeout_seconds": 90,
            "actions": [{
                "action": "save_pdf",
                "download_mode": "navigation",
                "url": (
                    "https://www.spd.ncrpo.pnp.gov.ph/wp-content/uploads/2024/02/"
                    "AsOfOct13_MWPs-with-Reward-criminality_1665621706.pdf"
                ),
                "filename_pattern": "{dataset_code}_{timestamp}.pdf",
                "timeout_seconds": 60,
                "max_size_bytes": 10_000_000,
            }],
            "validation": {"min_size_bytes": 10_000},
        },
        "parser": {
            "mode": "labeled_blocks",
            "record_start": "NAME",
            "label_font_pattern": r"(?i)bold",
            "end_pattern": r"Thursday,|Summary",
            "validation": {
                "page_pattern": (
                    r"(?m)^Thursday, (?P<reference_date_raw>13 October 2022) "
                    r"Page \d+ of 97\s*$"
                ),
                "expected_page_fields": {"reference_date_raw": "13 October 2022"},
                "summary_pattern": r"\((?P<record_count>\d+) detail records\)",
            },
            "columns": [
                {
                    "fields": [
                        {"label": "NAME", "field": "name_raw"},
                        {"label": "OFFENSE/S", "field": "offenses_raw", "required": True},
                        {"label": "ISSUING COURT", "field": "issuing_court_raw"},
                        {
                            "label": "CRIMINAL CASE NO.", "field": "case_numbers_raw",
                            "text_mode": "stored_characters",
                            "layout_field": "case_numbers_layout_raw",
                        },
                    ],
                },
                {
                    "fields": [
                        {
                            "label": "ALIAS", "field": "aliases_raw",
                            "text_mode": "stored_characters",
                            "layout_field": "aliases_layout_raw",
                        },
                        {"label": "REWARD", "field": "reward_raw", "required": True,
                         "pattern": r"[\d,]+\.\d{2}"},
                        {"label": "DILG MC NO.", "field": "dilg_mc_raw", "required": True},
                        {"label": "REGION", "field": "region_raw", "required": True},
                    ],
                },
            ],
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "name_type", "value": "Primary Name",
                    "when_field": "name_raw",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual", "overwrite": True},
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "identity_note",
                    "value": "Primary name is blank in the source. Identity is based on the listed alias; no primary name has been inferred.",
                    "when_field": "name_raw",
                    "when_pattern": r"^\s*$",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    # Keep identity stable when extraction fixes alias wrapping.
                    "fields": ["name_raw", "aliases_layout_raw", "dilg_mc_raw", "region_raw"],
                    "output_field": "unique_id",
                    "prefix": "PNP-REWARDS-CRIMINALITY-2022",
                },
            },
        ],
    },

    "PNP_PRO9_MOST_WANTED_2024": {
        "dataset_name": "PNP_PRO9_MOST_WANTED_2024",
        "download_method": "BYPASS",
        "url": (
            "https://pro9.pnp.gov.ph/wp-content/uploads/2024/08/"
            "02-TMWP-PROVINCIAL-LEVEL.pdf"
        ),
        "file_type": "pdf",
        "date_order": "DMY",
        "external_id_path": "unique_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "minimum_record_count": 34,
        "bypass_config": {
            "engine": "stealth_browser",
            "challenge": "cloudflare",
            "navigation_mode": "safe_get",
            "headless": False,
            "timeout_seconds": 90,
            "actions": [
                {
                    "action": "save_pdf",
                    "download_mode": "navigation",
                    "url": (
                        "https://pro9.pnp.gov.ph/wp-content/uploads/2024/08/"
                        "02-TMWP-PROVINCIAL-LEVEL.pdf"
                    ),
                    "filename_pattern": "{dataset_code}_{timestamp}.pdf",
                    "timeout_seconds": 60,
                    "max_size_bytes": 10_000_000,
                },
            ],
            "validation": {
                "min_size_bytes": 10_000,
            },
        },
        "parser": {
            "mode": "image_cards",
            "table_settings": {
                "vertical_strategy": "lines_strict",
                "horizontal_strategy": "lines_strict",
            },
            "record_pattern": r"(?i)Crime\s*Committed\s*:",
            "page_pattern": (
                r"(?m)^(?P<page_heading>(?:PROVINCIAL|CITY)\s+LEVEL\s*-\s*"
                r"[^:\n]+:\s*TOP\s+10\s+MOST\s+WANTED\s+PERSON\s+CY\s+\d{4})\s*$"
            ),
            "caption_field": "name_raw",
            "caption_font_pattern": r"(?i)bold",
            "body_field": "details_raw",
            "required_patterns": {
                "details_raw": (
                    r"(?is)(?:1\s*\.\s*)?Crime\s*Committed\s*:\s*.+?"
                    r"\s*(?:2\s*\.\s*)?Criminal\s*Case(?:\s*(?:No|Nr)\.?)?\s*:\s*.+?"
                    r"\s*(?:3\s*\.\s*)?Last\s*Known\s*Address\s*:\s*.+"
                )
            },
        },
        "preprocessing": [
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "page_heading",
                    "pattern": (
                        r"(?is)^(?P<list_level>PROVINCIAL|CITY)\s+LEVEL\s*-\s*"
                        r"(?P<issuing_unit>[^:]+):.*?\bCY\s*(?P<reference_year>\d{4})\s*$"
                    ),
                    "outputs": {
                        "list_level": "list_level_raw",
                        "issuing_unit": "issuing_unit_raw",
                        "reference_year": "reference_year_raw",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "name_raw",
                    "pattern": (
                        r"(?is)^\s*(?P<primary_name>.+?)"
                        r"(?:\s+A\.?\s*K\.?\s*A\.?\s+(?P<aliases>.+))?\s*$"
                    ),
                    "outputs": {
                        "primary_name": "primary_name",
                        "aliases": "aliases_raw",
                    },
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "details_raw",
                    "pattern": (
                        r"(?is)^\s*(?:1\s*\.\s*)?Crime\s*Committed\s*:\s*(?P<offenses>.+?)"
                        r"\s*(?:2\s*\.\s*)?Criminal\s*Case(?:\s*(?:No|Nr)\.?)?\s*:\s*"
                        r"(?P<case_numbers>.+?)(?:\s*Crime\s*Activity\s*:\s*(?P<activity>.+?))?"
                        r"\s*(?:3\s*\.\s*)?Last\s*Known\s*Address\s*:\s*(?P<address>.+?)\s*$"
                    ),
                    "outputs": {
                        "offenses": "offenses_raw",
                        "case_numbers": "case_numbers_raw",
                        "activity": "crime_activity_raw",
                        "address": "last_known_address_raw",
                    },
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                    "overwrite": True,
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["primary_name", "issuing_unit_raw"],
                    "output_field": "unique_id",
                    "prefix": "PNP-PRO9-MOST-WANTED",
                },
            },
        ],
    },

    "PNP_SDSPPO_MOST_WANTED": {
        "dataset_name": "PNP_SDSPPO_MOST_WANTED",
        "download_method": "BYPASS",
        "url": "https://sdsppo.pro13.pnp.gov.ph/?page_id=288",
        "file_type": "html",
        "date_order": "DMY",
        "external_id_path": "unique_id",
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "minimum_record_count": 18,
        "parser": {
            "mode": "ocr",
            "layout_path": "config/ocrLayouts/pnp_sdsppo_most_wanted.json",
            "engine": {
                "use_angle_classification": False
            },
            "document": {
                "recognition_scale": 2
            }
        },
        "bypass_config": {
            "engine": "stealth_browser",
            "challenge": "cloudflare",
            "navigation_mode": "safe_get",
            "headless": False,
            "timeout_seconds": 90,
            "actions": [
                {
                    "action": "save_html",
                    "embed_images": {
                        "content_selector": "article#post-288 .entry-content",
                        "expected_count": 4,
                        "timeout_seconds": 30
                    }
                }
            ],
            "validation": {
                "min_size_bytes": 100000
            }
        },
        "preprocessing": [
            {
                "handler": "extract_labelled_ocr_fields",
                "level": "record",
                "config": {
                    "input_field": "left_column_lines",
                    "labels": {
                        "REGION": "region_raw",
                        "NAME": "name_raw",
                        "JOR NO.": "joint_order_raw",
                        "POSITION": "position_raw",
                        "CC NO.": "case_numbers_raw"
                    }
                }
            },
            {
                "handler": "extract_labelled_ocr_fields",
                "level": "record",
                "config": {
                    "input_field": "right_column_lines",
                    "labels": {
                        "ALIAS": "aliases_raw",
                        "REWARD": "reward_raw",
                        "OFFENSE/S": "offenses_raw",
                        "ISSUING COURT": "issuing_court_raw"
                    }
                }
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "name_raw",
                    "pattern": "(?s)^\\s*(?P<primary_name>[^/]+?)(?:\\s*/\\s*(?P<alternate_name>.+))?\\s*$",
                    "outputs": {
                        "primary_name": "primary_name",
                        "alternate_name": "alternate_name_raw"
                    }
                }
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                    "overwrite": True
                }
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "primary_name"
                    ],
                    "output_field": "unique_id",
                    "prefix": "PNP-SDSPPO-MOST-WANTED"
                }
            }
        ],
    },

    "FINRA_INDIVIDUALS_BARRED": {
        "dataset_name": "FINRA_INDIVIDUALS_BARRED",
        "download_method": "HTTPS",
        "url": (
            "https://www.finra.org/rules-guidance/enforcement/"
            "individuals-barred-finra"
        ),
        "file_type": "html",
        "extraction_method": "SAVED_HTML_SPIDER",
        "source_config": (
            "config/watchlistSources/finra_individuals_barred.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 5000,
        "date_order": "MDY",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "api_config": {
            "enrich_profiles": True,
            "record_shape": {
                "id_path": "source_record_id",
            },
            "headers": {
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
            "timeout": 30,

            "retry": 6,
            "retry_delay_seconds": 5,
            "retry_backoff_multiplier": 2,
            "retry_max_delay_seconds": 60,

            "throttle_delay": 0.5,
            
            "detail": {
                "max_workers": 30,
                "retry_rounds": 3,
                "id_path": "list.crd",
                "url_template": (
                    "https://api.brokercheck.finra.org/"
                    "search/individual/{id}"
                ),
                "items_path": "hits.hits",
                "content_path": "_source.content",
                "content_is_json": True,
                "response_id_path": "basicInformation.individualId",
            },
        },

        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
        ],
    },

    "SAM_EXCLUSIONS": {
        "dataset_name": "SAM_EXCLUSIONS",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "url": (
            "https://api.sam.gov/data-services/v1/extracts"
        ),

        "download_file_type": "zip",
        "file_type": "csv",

        "download_params": {
            "fileType": "EXCLUSION",
            "sensitivity": "PUBLIC",
            "frequency": "DAILY",
            "version": "V2",
        },
        "download_params_env": {
            "api_key": "SAM_API_KEY",
        },
        "download_timeout": 180,
        "download_retry": 1,

        "external_id_path": "SAM Number",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "minimum_record_count": 100000,
        "preprocessing": [
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "Classification",
                    "pattern": r"^(?P<value>.*)$",
                    "outputs": {
                        "value": "SourceClassification",
                    },
                },
            },
        ],
    },

    "DBM_PH_GOVERNMENT_OFFICIALS_DIRECTORY": {
        "dataset_name": "DBM_PH_GOVERNMENT_OFFICIALS_DIRECTORY",
        "schedule": "weekly",
        "date_order": "YMD",
        "download_method": "HTTPS",
        "url_resolver": {
            "type": "latest_year_page",
            # If DBM changes the annual page URLs, search for the highest year
            # matching Government Directory (YYYY English Version).
            # https://www.dbm.gov.ph/index.php/component/finder/search?Itemid=116&q=directory
            "page_url_template": (
                "https://www.dbm.gov.ph/index.php/government-directory/"
                "{year}-english-version"
            ),
            "page_heading_template": "Government Directory ({year} English Version)",
            "first_year": 2018,
            "years_ahead": 5,
            # DBM redirects missing edition pages to its home page.
            "missing_redirect_url": "https://www.dbm.gov.ph/index.php",
            "download_path_suffix": ".pdf",
            "timeout": 60,
        },
        "file_type": "pdf",
        "require_pdf_header": True,
        "download_timeout": 120,
        "parser": {"mode": "dbm_directory"},
        "external_id_path": "source_record_id",
        # Each annual directory replaces the previous active assignment set.
        "versioning_strategy": "continuous",
        # All nine reviewed editions exceed 5,000 listings. Reject major
        # extraction loss before a partial snapshot can retire assignments.
        "minimum_record_count": 5000,
        "preprocessing": [
            {
                "handler": "prepare_dbm_directory",
                "level": "dataset",
                "config": {
                    "person_id": {
                        "fields": ["assignment_key"],
                        "output_field": "source_record_id",
                        "prefix": "DBM_PH",
                    },
                },
            },
        ],
    },

    "METI_FOREIGN_END_USER_LIST": {
        "dataset_name": "METI_FOREIGN_END_USER_LIST",
        "date_order": "YMD",
        "download_method": "HTTPS",
        "url": "https://www.meti.go.jp/policy/anpo/law00.html#userlist",
        "file_type": "xlsx",
        "sheet_name": "ユーザーリスト",
        "external_id_path": "source_record_id",
        "schedule": "every_7_days",
        "versioning_strategy": "continuous",
        "download_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0.0.0 Safari/537.36"
            ),
        },
        "url_resolver": {
            "type": "link_text",
            "source_page_url": "https://www.meti.go.jp/policy/anpo/law00.html#userlist",
            "value": "外国ユーザーリスト",
            "link_selector": "#userlist a[href$='.xlsx']",
            "encoding": "utf-8",
            "timeout": 30,
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Entity",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "企業名､組織名\nCompany or Organization",
                        "国名、地域名\nCountry or Region",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "METI_FOREIGN_END_USER_LIST",
                },
            },
        ],
    },
    "SAM_FASCSA_EXCLUSIONS": {
        "dataset_name": "SAM_FASCSA_EXCLUSIONS",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "url": (
            "https://api.sam.gov/data-services/v1/extracts"
        ),

        "file_type": "csv",

        "download_date_param": {
            "name": "fileName",
            "format": "FASCSAOrders%y%j.CSV",
            "timezone": "America/New_York",
            "publication_hour": 7,
        },
        "download_params_env": {
            "api_key": "SAM_API_KEY",
        },
        "download_timeout": 180,
        "download_retry": 1,

        "external_id_path": "source_record_id",
        "schedule": "daily",
        "versioning_strategy": "continuous",
        "required_csv_columns": [
            "Classification", "Name", "First", "Last", "Excluding Agency",
            "Active Date",
        ],
        "preprocessing": [
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "Classification",
                    "pattern": r"^(?P<value>.*)$",
                    "outputs": {
                        "value": "SourceClassification",
                    },
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "Classification", "Name", "First", "Middle", "Last", "Suffix",
                        "Unique Entity ID", "CAGE", "Excluding Agency", "Active Date",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "SAM_FASCSA_EXCLUSIONS",
                },
            },
        ],
    },
    "PCO_PH_OFFICIALS_DIRECTORY": {
        "dataset_name": "PCO_PH_OFFICIALS_DIRECTORY",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://pco.gov.ph/about/",
        "file_type": "html",
        "source_config": "config/watchlistSources/pco_ph_officials_directory.yaml",
        "external_id_path": "source_record_id",
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "actions": [
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": [
                    "pcoo-directory",
                    "pco-official-table",
                    "pco-division-table",
                    "pco-attached-agencies-table",
                ],
                "min_size_bytes": 10000,
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": [
                        "list.name",
                        "list.position",
                        "list.division_or_agency",
                    ],
                    "output_field": "source_record_id",
                    "prefix": "PCO_PH",
                },
            },
        ],
    },
    "DBP_ASSOCIATED_INDIVIDUALS": {
        "dataset_name": "DBP_ASSOCIATED_INDIVIDUALS",
        "date_order": "DMY",
        "download_method": "HTTPS",
        "download_headers": {
            "User-Agent": "python-requests/2.34.2",
        },
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.dbp.ph/about-dbp/board-of-directors-management/",
        "file_type": "html",
        "source_config": "config/watchlistSources/dbp_associated_individuals.yaml",
        "external_id_path": "source_record_id",
        "minimum_record_count": 20,
        "schedule": "weekly",
        "versioning_strategy": "continuous",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name_section_id"],
                    "output_field": "source_record_id",
                    "prefix": "DBP-ASSOCIATED-INDIVIDUAL",
                },
            },
        ],
    },
    "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM": {
        "dataset_name": "LANDBANK_BOARD_OF_DIRECTORS_AND_MANAGEMENT_TEAM",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.landbank.com/board-of-directors-and-management-team",
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/"
            "landbank_board_of_directors_and_management_team.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 10,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "imperva",
            "engine": "stealth_browser",
            "headless": False,
            "timeout_seconds": 120,
            "navigation_mode": "safe_get",
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": (
                        'a[href^="/board-of-directors-and-management-team/"]'
                    ),
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": [
                    "Board of Directors",
                    "Management Team",
                    "/board-of-directors-and-management-team/",
                ],
                "min_size_bytes": 10000,
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name", "list.section"],
                    "output_field": "source_record_id",
                    "prefix": "LANDBANK-BOARD-MANAGEMENT",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.as_of_text",
                    "pattern": (
                        r"(?i)^.*?\bas\s+of\s+"
                        r"(?P<effective_month>January|February|March|April|"
                        r"May|June|July|August|September|October|November|December)"
                        r"\s+(?P<effective_year>(?:19|20)\d{2}).*$"
                    ),
                    "outputs": {
                        "effective_month": "effective_month",
                        "effective_year": "effective_year",
                    },
                },
            },
        ],
    },
    "SSS_MANAGEMENT_DIRECTORY": {
        "dataset_name": "SSS_MANAGEMENT_DIRECTORY",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.sss.gov.ph/2026-management-directory/",
        "file_type": "html",
        "source_config": "config/watchlistSources/sss_management_directory.yaml",
        "external_id_path": "source_record_id",
        "minimum_record_count": 20,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name"],
                    "output_field": "source_record_id",
                    "prefix": "SSS-MANAGEMENT",
                },
            },
        ],
    },
    "GSIS_MANAGEMENT_DIRECTORY": {
        "dataset_name": "GSIS_MANAGEMENT_DIRECTORY",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.gsis.gov.ph/management-directory/",
        "file_type": "html",
        "source_config": "config/watchlistSources/gsis_management_directory.yaml",
        "external_id_path": "source_record_id",
        # The live page currently exposes 43 assignment rows.
        # Keep a small buffer for ordinary staffing changes while still
        # rejecting a partial crawl.
        "minimum_record_count": 40,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "navigation_mode": "safe_get",
            "body_wait_seconds": 60,
            "actions": [
                {
                    "action": "wait",
                    "type": "text",
                    "text": "List of Officials and Contact Information",
                    "timeout": 120,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": [
                    "LIST OF OFFICIALS AND CONTACT INFORMATION",
                    "Office of the President and General Manager",
                    "Contact Number/s",
                ],
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    # Keep concurrent assignments as separate source records.
                    "fields": ["list.name", "list.position", "list.department"],
                    "output_field": "source_record_id",
                    "prefix": "GSIS-MANAGEMENT",
                },
            },
        ],
    },
    "PHILHEALTH_BOARD_OF_DIRECTORS": {
        "dataset_name": "PHILHEALTH_BOARD_OF_DIRECTORS",
        "date_order": "MDY",
        "download_method": "HTTPS",
        "download_headers": {
            "User-Agent": "python-requests/2.34.2",
        },
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.philhealth.gov.ph/about_us/bod.php",
        "file_type": "html",
        "source_config": (
            "config/watchlistSources/"
            "philhealth_board_of_directors.yaml"
        ),
        "external_id_path": "source_record_id",
        "minimum_record_count": 20,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "detail_file_path",
                "source_url_field": "detail_url",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "entity_type",
                    "value": "Individual",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name", "list.section"],
                    "output_field": "source_record_id",
                    "prefix": "PHILHEALTH-BOARD",
                },
            },
            {
                "handler": "split_field_regex",
                "level": "record",
                "config": {
                    "input_field": "list.assumed_line",
                    "pattern": (
                        r"(?is)^.*?\bAssumed(?:\s+duties)?\s+on\s+"
                        r"(?P<assumed_month>January|February|March|April|"
                        r"May|June|July|August|September|October|November|December)"
                        r"\s+(?P<assumed_day>\d{1,2})\s*,?\s+"
                        r"(?P<assumed_year>(?:19|20)\d{2})"
                        r"(?:\s*-\s*Present)?\s*"
                        r"(?:Age:\s*(?P<age>\d{1,3}))?.*$"
                    ),
                    "outputs": {
                        "assumed_month": "assumed_month",
                        "assumed_day": "assumed_day",
                        "assumed_year": "assumed_year",
                        "age": "age",
                    },
                },
            },
        ],
    },
    "PDIC_PH_ASSOCIATED_INDIVIDUALS": {
        "dataset_name": "PDIC_PH_ASSOCIATED_INDIVIDUALS",
        "date_order": "DMY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.pdic.gov.ph/about-pdic#about-pdic-link-ap_gov_board_of_directors",
        "file_type": "html",
        "source_config": "config/watchlistSources/pdic_ph_associated_individuals.yaml",
        "external_id_path": "source_record_id",
        "minimum_record_count": 7,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "engine": "stealth_browser",
            "headless": True,
            "timeout_seconds": 90,
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": ".about-pdic-cms-body p strong",
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": ["Board of Directors"],
                "min_size_bytes": 10000,
            },
        },
        "attachments": [
            {
                "scope": "member",
                "attachment_type": "DOCUMENT",
                "local_path_field": "DocumentFilePaths",
                "source_url_field": "DocumentFileUrls",
            },
        ],
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["source_record_id"],
                    "output_field": "source_record_id",
                    "prefix": "PDIC-PH",
                },
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "source_page_url",
                    "value": "https://www.pdic.gov.ph/about-pdic#about-pdic-link-ap_gov_board_of_directors",
                },
            },
        ],
    },

    "PAGIBIG_PH_SENIOR_VICE_PRESIDENTS": {
        "dataset_name": "PAGIBIG_PH_SENIOR_VICE_PRESIDENTS",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.pagibigfund.gov.ph/about_peoplebehind.html#senior-vice-presidents",
        "file_type": "html",
        "source_config": "config/watchlistSources/pagibig_ph_senior_vice_presidents.yaml",
        "external_id_path": "source_record_id",
        "minimum_record_count": 2,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "engine": "stealth_browser",
            "headless": True,
            "timeout_seconds": 90,
            "actions": [
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": "#senior-vice-presidents .senior-vp-card",
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": ["senior-vice-presidents", "senior-vp-card"],
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {
                    "output_field": "organization",
                    "value": "Home Development Mutual Fund (Pag-IBIG Fund)",
                },
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name", "list.sector"],
                    "output_field": "source_record_id",
                    "prefix": "PAGIBIG-PH-SVP",
                },
            },
        ],
    },

    "GSIS_BOARD_OF_TRUSTEES": {
        "dataset_name": "GSIS_BOARD_OF_TRUSTEES",
        "date_order": "MDY",
        "download_method": "BYPASS",
        "extraction_method": "SAVED_HTML_SPIDER",
        "url": "https://www.gsis.gov.ph/board-of-trustees/",
        "file_type": "html",
        "source_config": "config/watchlistSources/gsis_board_of_trustees.yaml",
        "external_id_path": "source_record_id",
        "minimum_record_count": 10,
        "schedule": "monthly",
        "versioning_strategy": "continuous",
        "bypass_config": {
            "challenge": "cloudflare",
            "headless": False,
            "timeout_seconds": 120,
            "navigation_mode": "safe_get",
            "actions": [
                {
                    "action": "wait",
                    "type": "text",
                    "text": "Chairperson",
                    "timeout": 120,
                },
                {
                    "action": "wait",
                    "type": "selector",
                    "selector": ".pname",
                    "timeout": 60,
                },
                {
                    "action": "save_html",
                    "filename_pattern": "{dataset_code}_{timestamp}.html",
                },
            ],
            "validation": {
                "required_content": [
                    "pname",
                    "Board of Trustees",
                    "Chairperson",
                ],
            },
        },
        "preprocessing": [
            {
                "handler": "set_constant_field",
                "level": "record",
                "config": {"output_field": "entity_type", "value": "Individual"},
            },
            {
                "handler": "generate_composite_id",
                "level": "record",
                "config": {
                    "fields": ["list.name"],
                    "output_field": "source_record_id",
                    "prefix": "GSIS-BOARD",
                },
            },
        ],
    },

}
