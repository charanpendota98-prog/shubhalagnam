# Route inventory (generated)

Generated from code by `backend/gen_route_inventory.py`. Do not edit by hand: stage the source tree, set `TREE=$(git write-tree)`, then run
`python3 backend/gen_route_inventory.py --tree "$TREE"` to rewrite or add `--check` to verify. Commit the result. `backend/test_route_inventory.py`
fails CI when this file is stale. It lists what exists; auth rules and behavior live in the code and tests.

Backend: 516 method+path registrations. Frontend: 116 page routes.

## Backend routes

| Method | Path | Handler | Module |
|---|---|---|---|
| GET | `/` | `root` | `main` |
| GET | `/api/admin/abuse` | `admin_abuse` | `main` |
| GET | `/api/admin/ads` | `api_admin_ads` | `main` |
| GET | `/api/admin/ads/stats` | `api_admin_ads_stats` | `main` |
| POST | `/api/admin/ads/{cid}/action` | `api_admin_ads_action` | `main` |
| POST | `/api/admin/ads/{cid}/approve` | `api_admin_ads_approve` | `main` |
| POST | `/api/admin/ads/{cid}/update` | `api_admin_ads_update` | `main` |
| POST | `/api/admin/ai-assist/kill-switch` | `api_admin_ai_kill_switch` | `routers.enterprise_router` |
| POST | `/api/admin/ai-assist/triage` | `api_admin_ai_triage` | `routers.enterprise_router` |
| GET | `/api/admin/analytics/funnel` | `api_admin_funnel_summary` | `routers.enterprise_router` |
| GET | `/api/admin/appeals` | `api_admin_appeals` | `routers.ecosystem_router` |
| POST | `/api/admin/appeals/{appeal_id}/resolve` | `api_admin_resolve_appeal` | `routers.ecosystem_router` |
| GET | `/api/admin/appointments` | `api_admin_appointments` | `routers.phase2_router` |
| POST | `/api/admin/appointments/{appointment_id}/status` | `api_admin_update_appointment` | `routers.phase2_router` |
| POST | `/api/admin/approve/{tsap_id}` | `admin_approve` | `main` |
| GET | `/api/admin/assist-orders` | `api_assist_list` | `main` |
| POST | `/api/admin/assist-orders` | `api_assist_create` | `main` |
| POST | `/api/admin/assist-orders/{order_id}/paid` | `api_assist_paid` | `main` |
| POST | `/api/admin/assist-orders/{order_id}/profiles` | `api_assist_attach` | `main` |
| GET | `/api/admin/astro/queue` | `api_astro_queue` | `main` |
| GET | `/api/admin/astro/queue/{jid}/file` | `api_astro_jathakam_file` | `main` |
| GET | `/api/admin/astro/stats` | `api_astro_stats` | `main` |
| POST | `/api/admin/astro/verify/{jid}` | `api_astro_verify` | `main` |
| GET | `/api/admin/audit` | `api_admin_audit` | `main` |
| GET | `/api/admin/backup/export` | `api_admin_backup_export` | `main` |
| POST | `/api/admin/backup/import` | `api_admin_backup_import` | `main` |
| POST | `/api/admin/bulk-profiles` | `retired_profile_seed_routes` | `main` |
| GET | `/api/admin/channels/coverage` | `api_admin_chan_coverage` | `main` |
| POST | `/api/admin/channels/import` | `api_admin_chan_import` | `main` |
| POST | `/api/admin/channels/link` | `api_admin_chan_link` | `main` |
| GET | `/api/admin/channels/map` | `api_admin_chan_map` | `main` |
| GET | `/api/admin/cms` | `api_admin_cms` | `main` |
| POST | `/api/admin/cms/banners` | `api_admin_cms_banner` | `main` |
| POST | `/api/admin/cms/delete` | `api_admin_cms_delete` | `main` |
| POST | `/api/admin/cms/pages` | `api_admin_cms_page` | `main` |
| POST | `/api/admin/cms/seed` | `api_admin_cms_seed_retired` | `main` |
| POST | `/api/admin/cms/stories` | `api_admin_cms_story` | `main` |
| POST | `/api/admin/daily-matches` | `daily_matches_set` | `main` |
| GET | `/api/admin/daily-matches/candidates` | `daily_matches_candidates` | `main` |
| POST | `/api/admin/dr/drill` | `api_admin_dr_drill` | `routers.enterprise_router` |
| POST | `/api/admin/events` | `api_admin_create_event` | `routers.enterprise_router` |
| GET | `/api/admin/export/leads` | `api_admin_export_leads_alias` | `main` |
| GET | `/api/admin/export/leads.csv` | `admin_export_leads` | `main` |
| GET | `/api/admin/export/payments` | `api_admin_export_payments_alias` | `main` |
| GET | `/api/admin/export/payments.csv` | `admin_export_payments` | `main` |
| GET | `/api/admin/export/users` | `api_admin_export_users_alias` | `main` |
| GET | `/api/admin/export/users.csv` | `admin_export_users` | `main` |
| GET | `/api/admin/flags` | `api_admin_get_flags` | `routers.enterprise_router` |
| POST | `/api/admin/flags` | `api_admin_set_flag` | `routers.enterprise_router` |
| POST | `/api/admin/grant-plan` | `api_admin_grant_plan` | `main` |
| GET | `/api/admin/health` | `api_admin_health` | `main` |
| GET | `/api/admin/identity/reconcile` | `api_admin_identity_reconcile` | `routers.phase2_router` |
| POST | `/api/admin/identity/sync` | `api_admin_identity_sync` | `routers.phase2_router` |
| GET | `/api/admin/legal-holds` | `api_admin_list_legal_holds` | `routers.enterprise_router` |
| POST | `/api/admin/legal-holds` | `api_admin_place_legal_hold` | `routers.enterprise_router` |
| POST | `/api/admin/legal-holds/{hold_id}/release` | `api_admin_release_legal_hold` | `routers.enterprise_router` |
| POST | `/api/admin/link-telegram` | `api_admin_link_tg` | `main` |
| POST | `/api/admin/make_premium/{tsap_id}` | `admin_make_premium` | `main` |
| POST | `/api/admin/manual-plan-activate` | `api_admin_manual_plan_activate_body` | `main` |
| GET | `/api/admin/match-send/copy-list` | `api_copy_list` | `main` |
| POST | `/api/admin/match-send/deliver` | `api_match_deliver` | `main` |
| GET | `/api/admin/match-send/{buyer_id}` | `api_match_send` | `main` |
| GET | `/api/admin/media/quarantine` | `api_admin_media_quarantine` | `routers.enterprise_router` |
| GET | `/api/admin/offers` | `api_admin_offers_list` | `main` |
| POST | `/api/admin/offers` | `api_admin_offer_create` | `main` |
| POST | `/api/admin/offers/seed` | `api_admin_offers_seed` | `main` |
| DELETE | `/api/admin/offers/{code}` | `api_admin_offer_delete` | `main` |
| PUT | `/api/admin/offers/{code}` | `api_admin_offer_update` | `main` |
| POST | `/api/admin/offers/{code}/toggle` | `api_admin_offer_toggle` | `main` |
| POST | `/api/admin/orgs` | `api_admin_create_org` | `routers.enterprise_router` |
| POST | `/api/admin/outbox/dispatch` | `api_admin_dispatch_outbox` | `routers.enterprise_router` |
| POST | `/api/admin/outbox/enqueue` | `api_admin_enqueue_outbox` | `routers.enterprise_router` |
| GET | `/api/admin/payments` | `api_admin_payments` | `main` |
| POST | `/api/admin/payments/{order_id}/confirm` | `api_admin_pay_confirm` | `main` |
| POST | `/api/admin/payments/{order_id}/refund` | `api_admin_pay_refund` | `main` |
| GET | `/api/admin/payouts` | `admin_payout_list` | `main` |
| POST | `/api/admin/payouts/{request_id}/action` | `admin_payout_action` | `main` |
| GET | `/api/admin/photos/pending` | `admin_photos_pending` | `main` |
| POST | `/api/admin/photos/review` | `admin_photos_review` | `main` |
| GET | `/api/admin/photos/{tsap_id}/content` | `admin_photo_content` | `main` |
| GET | `/api/admin/poster` | `api_admin_poster` | `main` |
| POST | `/api/admin/poster/gaps` | `api_admin_poster_gaps` | `main` |
| GET | `/api/admin/profiles` | `api_admin_profiles` | `main` |
| POST | `/api/admin/profiles/{tsap_id}/activate-plan` | `api_admin_activate_plan` | `main` |
| POST | `/api/admin/profiles/{tsap_id}/ban` | `api_admin_ban` | `main` |
| POST | `/api/admin/profiles/{tsap_id}/id-verification` | `api_admin_id_verification` | `main` |
| POST | `/api/admin/profiles/{tsap_id}/unban` | `api_admin_unban` | `main` |
| GET | `/api/admin/push/queue` | `admin_push_queue` | `main` |
| GET | `/api/admin/referrals/ledger` | `admin_referrals_ledger` | `main` |
| GET | `/api/admin/referrals/partners` | `api_admin_referrals_partners_alias` | `main` |
| GET | `/api/admin/referrals/partners.csv` | `admin_referrals_csv` | `main` |
| POST | `/api/admin/referrals/pay-full` | `admin_pay_wallet_full` | `main` |
| GET | `/api/admin/referrals/report` | `admin_referrals_report` | `main` |
| POST | `/api/admin/refund/{tsap_id}` | `admin_refund` | `main` |
| GET | `/api/admin/refunds` | `api_admin_refunds` | `routers.enterprise_router` |
| POST | `/api/admin/refunds/{refund_id}/resolve` | `api_admin_resolve_refund` | `routers.enterprise_router` |
| GET | `/api/admin/retention/preview` | `admin_retention_preview` | `main` |
| POST | `/api/admin/retention/run` | `admin_retention_run` | `main` |
| POST | `/api/admin/search-v2/rebuild` | `api_admin_rebuild_search_v2` | `routers.enterprise_router` |
| POST | `/api/admin/seed-launch` | `retired_profile_seed_routes` | `main` |
| POST | `/api/admin/showcase` | `showcase_set` | `main` |
| GET | `/api/admin/showcase/candidates` | `showcase_candidates` | `main` |
| GET | `/api/admin/spotlight/queue` | `admin_spotlight_queue` | `main` |
| POST | `/api/admin/spotlight/{promo_id}/action` | `admin_spotlight_action` | `main` |
| GET | `/api/admin/stories` | `api_admin_stories` | `main` |
| POST | `/api/admin/stories/{story_id}/action` | `admin_story_action` | `main` |
| POST | `/api/admin/support-bot/kill` | `api_admin_bot_kill` | `routers.support_bot_router` |
| GET | `/api/admin/support-bot/overview` | `api_admin_bot_overview` | `routers.support_bot_router` |
| GET | `/api/admin/support-bot/ticket/{ticket_id}` | `api_admin_bot_ticket` | `routers.support_bot_router` |
| POST | `/api/admin/support-bot/ticket/{ticket_id}/status` | `api_admin_bot_ticket_status` | `routers.support_bot_router` |
| GET | `/api/admin/support/tickets` | `api_admin_support_tickets` | `routers.ecosystem_router` |
| POST | `/api/admin/support/tickets/{ticket_id}/reply` | `api_admin_reply_support_ticket` | `routers.ecosystem_router` |
| POST | `/api/admin/upgrade-user` | `api_admin_grant_plan` | `main` |
| POST | `/api/admin/users/{tsap_id}/force-logout` | `admin_force_logout` | `main` |
| GET | `/api/admin/vendors` | `admin_vendor_list` | `main` |
| GET | `/api/admin/vendors/revenue/summary` | `admin_vendor_revenue` | `main` |
| POST | `/api/admin/vendors/{vendor_id}/action` | `admin_vendor_action` | `main` |
| POST | `/api/admin/vendors/{vendor_id}/token` | `admin_vendor_token` | `main` |
| GET | `/api/admin/verification/queue` | `api_admin_verification_queue` | `routers.ecosystem_router` |
| POST | `/api/admin/verification/{record_id}/review` | `api_admin_verification_review` | `routers.ecosystem_router` |
| GET | `/api/admin/wa/numbers` | `admin_wa_numbers` | `main` |
| POST | `/api/admin/wa/numbers` | `admin_wa_number_add` | `main` |
| DELETE | `/api/admin/wa/numbers/{name}` | `admin_wa_number_delete` | `main` |
| POST | `/api/admin/wa/numbers/{name}` | `admin_wa_number_update` | `main` |
| GET | `/api/admin/wa/numbers/{name}/auth` | `admin_wa_auth_status` | `main` |
| POST | `/api/admin/wa/numbers/{name}/auth/pairing-code` | `admin_wa_pairing_code` | `main` |
| GET | `/api/admin/wa/numbers/{name}/auth/qr` | `admin_wa_auth_qr` | `main` |
| GET | `/api/admin/wa/numbers/{name}/auth/status` | `admin_wa_auth_status` | `main` |
| GET | `/api/admin/whoami` | `admin_whoami` | `main` |
| GET | `/api/ads` | `api_ads_serve` | `main` |
| GET | `/api/ads/list` | `api_ads_list` | `main` |
| POST | `/api/ads/quote` | `api_ads_quote` | `main` |
| GET | `/api/ads/rates` | `api_ads_rates` | `main` |
| POST | `/api/ads/{cid}/click` | `api_ads_click` | `main` |
| POST | `/api/ambassadors/apply` | `api_apply_ambassador` | `routers.enterprise_router` |
| POST | `/api/analytics/coarse-event` | `api_record_coarse_event` | `routers.enterprise_router` |
| POST | `/api/appointments/book` | `api_book_appointment` | `routers.phase2_router` |
| GET | `/api/appointments/{tsap_id}` | `api_member_appointments` | `routers.phase2_router` |
| GET | `/api/assistant/briefing/{tsap_id}` | `api_assistant_briefing` | `main` |
| GET | `/api/assistant/digest/{tsap_id}` | `api_assistant_digest` | `main` |
| GET | `/api/assistant/tips/{tsap_id}` | `api_assistant_tips` | `main` |
| GET | `/api/astro/chart` | `api_astro_chart_default` | `main` |
| GET | `/api/astro/chart/{tsap_id}` | `api_astro_chart` | `main` |
| GET | `/api/astro/dosha/{tsap_id}` | `api_dosha` | `main` |
| GET | `/api/astro/guna` | `api_guna` | `main` |
| POST | `/api/astro/jathakam/upload` | `api_jathakam_upload` | `main` |
| GET | `/api/astro/jathakam/{tsap_id}` | `api_jathakam_status` | `main` |
| GET | `/api/astro/muhurtham` | `api_astro_muhurtham` | `main` |
| GET | `/api/astro/report/download` | `api_download_astro_report` | `main` |
| POST | `/api/auth/add-email` | `add_email` | `main` |
| GET | `/api/auth/capabilities` | `auth_capabilities` | `main` |
| POST | `/api/auth/demo-token` | `retired_demo_token` | `main` |
| POST | `/api/auth/forgot` | `auth_forgot` | `main` |
| POST | `/api/auth/forgot-email` | `forgot_email` | `main` |
| POST | `/api/auth/login-password` | `auth_login_password` | `main` |
| POST | `/api/auth/logout-everywhere` | `auth_logout_everywhere` | `main` |
| POST | `/api/auth/passkey/login/begin` | `passkey_login_begin` | `main` |
| POST | `/api/auth/passkey/login/finish` | `passkey_login_finish` | `main` |
| POST | `/api/auth/passkey/register/begin` | `passkey_register_begin` | `main` |
| POST | `/api/auth/passkey/register/finish` | `passkey_register_finish` | `main` |
| POST | `/api/auth/reset` | `auth_reset` | `main` |
| POST | `/api/auth/reset-email` | `reset_email` | `main` |
| POST | `/api/auth/send-verify-email` | `send_verify_email` | `main` |
| GET | `/api/auth/verify` | `auth_verify` | `main` |
| POST | `/api/auth/verify-email` | `verify_email` | `main` |
| POST | `/api/block` | `api_block` | `main` |
| GET | `/api/blocks/{tsap_id}` | `api_blocks` | `main` |
| GET | `/api/blog` | `api_blog_posts` | `main` |
| POST | `/api/boost/buy` | `boost_buy` | `main` |
| GET | `/api/boost/packs` | `boost_packs` | `main` |
| GET | `/api/bot/matches` | `api_bot_matches` | `main` |
| GET | `/api/bots/health` | `bots_health` | `main` |
| GET | `/api/bundles` | `api_list_vendor_bundles` | `routers.enterprise_router` |
| POST | `/api/bundles/enquire` | `api_submit_bundle_enquiry` | `routers.enterprise_router` |
| POST | `/api/bureaus/create` | `api_create_bureau` | `routers.phase2_router` |
| POST | `/api/bureaus/{bureau_id}/clients` | `api_add_bureau_client` | `routers.phase2_router` |
| POST | `/api/bureaus/{bureau_id}/seats` | `api_add_bureau_seat` | `routers.phase2_router` |
| POST | `/api/bureaus/{bureau_id}/seats/{seat_id}/revoke` | `api_revoke_bureau_seat` | `routers.phase2_router` |
| GET | `/api/bureaus/{bureau_id}/workspace` | `api_get_bureau_workspace` | `routers.phase2_router` |
| GET | `/api/castes` | `api_castes_list` | `main` |
| GET | `/api/channels` | `channels` | `main` |
| GET | `/api/channels/join` | `api_channels_join` | `main` |
| GET | `/api/channels/links` | `channels_links` | `main` |
| GET | `/api/channels/photo/{key}.png` | `channel_photo` | `main` |
| POST | `/api/channels/route` | `channels_route` | `main` |
| GET | `/api/channels/routing-eligible` | `channels_routing_eligible` | `main` |
| GET | `/api/channels/setup-plan` | `channels_setup_plan` | `main` |
| GET | `/api/channels/{key}/kit` | `channel_kit` | `main` |
| GET | `/api/cms/banners` | `api_cms_banners` | `main` |
| GET | `/api/cms/pages` | `api_cms_pages` | `main` |
| GET | `/api/cms/pages/{slug}` | `api_cms_page` | `main` |
| GET | `/api/cms/stories` | `api_cms_stories` | `main` |
| GET | `/api/cms/tags` | `api_cms_tags` | `main` |
| GET | `/api/consent/log/{tsap_id}` | `consent_log_endpoint` | `main` |
| GET | `/api/contact/authorize-check` | `api_live_contact_authorize_check` | `routers.enterprise_router` |
| POST | `/api/contact/resolve` | `api_contact_resolve` | `main` |
| POST | `/api/contact/token` | `api_contact_token` | `main` |
| GET | `/api/control/ads` | `control_ads_list` | `main` |
| POST | `/api/control/ads/create` | `control_ads_create` | `main` |
| POST | `/api/control/ads/{cid}/action` | `control_ads_action` | `main` |
| GET | `/api/control/analytics` | `control_analytics` | `main` |
| GET | `/api/control/astro-check` | `control_astro_check` | `main` |
| GET | `/api/control/bureaus` | `control_bureaus` | `main` |
| GET | `/api/control/castes` | `control_castes_list` | `main` |
| GET | `/api/control/channels/coverage` | `control_channels_coverage` | `main` |
| GET | `/api/control/demand-matrix` | `control_demand_matrix` | `main` |
| GET | `/api/control/directory` | `control_directory` | `main` |
| GET | `/api/control/high-intent-leads` | `control_high_intent_leads` | `main` |
| POST | `/api/control/login` | `control_login` | `main` |
| POST | `/api/control/logout` | `control_logout` | `main` |
| GET | `/api/control/matchmaker/{profile_id}` | `control_matchmaker` | `main` |
| GET | `/api/control/me` | `control_me` | `main` |
| GET | `/api/control/operations` | `control_operations` | `main` |
| GET | `/api/control/payouts/queue` | `control_payouts_queue` | `main` |
| POST | `/api/control/payouts/{request_id}/action` | `control_payout_action` | `main` |
| GET | `/api/control/profile-queue` | `control_profile_queue` | `main` |
| POST | `/api/control/profile/{tsap_id}/action` | `control_profile_action` | `main` |
| POST | `/api/control/profile/{tsap_id}/counselor-note` | `control_add_counselor_note` | `main` |
| GET | `/api/control/profile/{tsap_id}/counselor-notes` | `control_get_counselor_notes` | `main` |
| POST | `/api/control/profile/{tsap_id}/upgrade` | `control_profile_upgrade` | `main` |
| POST | `/api/control/profiles/add` | `control_add_profile` | `main` |
| POST | `/api/control/referral/adjust` | `control_referral_adjust` | `main` |
| POST | `/api/control/referral/backfill` | `control_referral_backfill` | `main` |
| GET | `/api/control/referral/bans` | `control_referral_bans` | `main` |
| POST | `/api/control/referral/bans` | `control_referral_ban_create` | `main` |
| POST | `/api/control/referral/bans/{ban_id}/lift` | `control_referral_ban_lift` | `main` |
| GET | `/api/control/referral/config` | `control_referral_config_get` | `main` |
| POST | `/api/control/referral/config` | `control_referral_config_set` | `main` |
| GET | `/api/control/referral/kill-switch` | `control_referral_kill_state` | `main` |
| POST | `/api/control/referral/kill-switch` | `control_referral_kill_set` | `main` |
| POST | `/api/control/referral/member/{member_id}/flag-action` | `control_referral_flag_action` | `main` |
| GET | `/api/control/referral/overview` | `control_referral_overview` | `main` |
| GET | `/api/control/referral/reconcile` | `control_referral_reconcile_latest` | `main` |
| POST | `/api/control/referral/reconcile` | `control_referral_reconcile_run` | `main` |
| POST | `/api/control/referral/reconcile/ack` | `control_referral_reconcile_ack` | `main` |
| GET | `/api/control/referral/review` | `control_referral_review` | `main` |
| GET | `/api/control/reports` | `control_reports` | `main` |
| POST | `/api/control/reports/{report_id}/resolve` | `control_report_resolve` | `main` |
| GET | `/api/control/spotlight/queue` | `control_spotlight_queue` | `main` |
| POST | `/api/control/spotlight/{promo_id}/action` | `control_spotlight_action` | `main` |
| GET | `/api/control/stories` | `control_stories` | `main` |
| POST | `/api/control/stories/{story_id}/action` | `control_story_action` | `main` |
| GET | `/api/control/summary` | `control_summary` | `main` |
| POST | `/api/control/support-bot/kill` | `api_control_bot_kill` | `routers.support_bot_router` |
| GET | `/api/control/support-bot/overview` | `api_control_bot_overview` | `routers.support_bot_router` |
| GET | `/api/control/support-bot/ticket/{ticket_id}` | `api_control_bot_ticket` | `routers.support_bot_router` |
| POST | `/api/control/support-bot/ticket/{ticket_id}/status` | `api_control_bot_ticket_status` | `routers.support_bot_router` |
| GET | `/api/control/vendors` | `control_vendors_list` | `main` |
| GET | `/api/control/vendors/revenue` | `control_vendors_revenue` | `main` |
| POST | `/api/control/vendors/{vendor_id}/action` | `control_vendor_action` | `main` |
| GET | `/api/control/worker/ops` | `control_worker_ops` | `main` |
| POST | `/api/credits/buy` | `credits_buy` | `main` |
| POST | `/api/credits/deduct/{tsap_id}` | `deduct_credit_api` | `main` |
| GET | `/api/credits/{tsap_id}` | `credits_endpoint` | `main` |
| GET | `/api/credits/{tsap_id}/ledger` | `api_member_credit_ledger` | `routers.ecosystem_router` |
| GET | `/api/daily-matches` | `daily_matches_public` | `main` |
| POST | `/api/demo/seed` | `retired_demo_seed` | `main` |
| GET | `/api/digest/personal/preview` | `digest_personal_preview` | `main` |
| POST | `/api/digest/personal/run` | `digest_personal_run` | `main` |
| GET | `/api/digest/preview` | `digest_preview` | `main` |
| GET | `/api/districts` | `api_districts_stats` | `main` |
| GET | `/api/districts/stats` | `api_districts_stats` | `main` |
| GET | `/api/events` | `api_list_events` | `routers.enterprise_router` |
| POST | `/api/events/{event_id}/rsvp` | `api_rsvp_event` | `routers.enterprise_router` |
| GET | `/api/facets` | `search_facets_endpoint` | `main` |
| POST | `/api/family/accept-invite` | `api_family_accept_invite` | `routers.ecosystem_router` |
| GET | `/api/family/{tsap_id}` | `api_family_hub` | `routers.ecosystem_router` |
| POST | `/api/family/{tsap_id}/invite` | `api_family_invite` | `routers.ecosystem_router` |
| POST | `/api/family/{tsap_id}/revoke/{collaborator_id}` | `api_family_revoke` | `routers.ecosystem_router` |
| POST | `/api/family/{tsap_id}/suggest` | `api_family_suggest_match` | `routers.ecosystem_router` |
| GET | `/api/featured/caste-showcase` | `api_featured_caste_showcase` | `main` |
| GET | `/api/flags` | `api_get_flags` | `routers.enterprise_router` |
| GET | `/api/free-plan` | `free_plan_clarity` | `main` |
| GET | `/api/gothram/check` | `gothram_check` | `main` |
| GET | `/api/health` | `api_health` | `main` |
| GET | `/api/home/teasers` | `home_teasers` | `main` |
| GET | `/api/insights/demand` | `api_k_anonymous_demand_insights` | `routers.enterprise_router` |
| GET | `/api/interest/coach` | `api_interest_coach` | `main` |
| GET | `/api/interest/inbox/{tsap_id}` | `interest_inbox` | `main` |
| POST | `/api/interest/respond` | `interest_respond` | `main` |
| POST | `/api/interest/send` | `interest_send` | `main` |
| GET | `/api/interest/sent/{tsap_id}` | `interest_sent` | `main` |
| GET | `/api/interest/status/{request_id}` | `interest_status` | `main` |
| GET | `/api/interest/{request_id}/timeline` | `api_interest_timeline` | `main` |
| GET | `/api/inventory` | `api_inventory` | `main` |
| POST | `/api/lagna-patrika/generate` | `api_generate_lagna_patrika` | `main` |
| GET | `/api/leads` | `api_leads` | `main` |
| POST | `/api/leads/followup/{lead_id}` | `api_lead_followup` | `main` |
| POST | `/api/leads/quick` | `api_lead_quick` | `main` |
| GET | `/api/leads/stats` | `api_lead_stats` | `main` |
| GET | `/api/legal/acceptance` | `api_legal_acceptance` | `main` |
| POST | `/api/link-telegram` | `api_link_telegram` | `main` |
| GET | `/api/match/score` | `api_match_score` | `main` |
| POST | `/api/match/score` | `api_match_score_raw` | `main` |
| POST | `/api/matches/compare-profiles` | `api_compare_profiles` | `main` |
| GET | `/api/matches/compatibility-radar/{applicant_id}/{candidate_id}` | `api_compatibility_radar` | `main` |
| GET | `/api/matches/partner-preferred` | `get_partner_preferred_matches` | `main` |
| GET | `/api/matches/smart-alerts` | `smart_matches_alerts` | `main` |
| GET | `/api/matches/{tsap_id}` | `get_matches` | `main` |
| GET | `/api/matches/{tsap_id}/categories` | `api_categorized_matches` | `routers.ecosystem_router` |
| GET | `/api/matches/{viewer_id}/insights/{profile_id}` | `api_profile_insights` | `main` |
| GET | `/api/me/{tsap_id}/activity` | `api_member_activity` | `main` |
| GET | `/api/me/{tsap_id}/alert-preferences` | `api_get_alert_preferences` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/alert-preferences` | `api_update_alert_preferences` | `routers.phase2_router` |
| GET | `/api/me/{tsap_id}/data-export` | `api_member_data_export` | `routers.ecosystem_router` |
| GET | `/api/me/{tsap_id}/public-preview-consent` | `get_public_preview_consent` | `main` |
| POST | `/api/me/{tsap_id}/public-preview-consent` | `set_public_preview_consent` | `main` |
| POST | `/api/me/{tsap_id}/referral-leaderboard-opt-in` | `referral_leaderboard_opt_in` | `main` |
| GET | `/api/me/{tsap_id}/review-links` | `api_list_review_links` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/review-links` | `api_create_review_link` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/review-links/{link_id}/revoke` | `api_revoke_review_link` | `routers.phase2_router` |
| GET | `/api/me/{tsap_id}/saved-search-digest` | `api_saved_search_digest` | `routers.phase2_router` |
| GET | `/api/me/{tsap_id}/sessions` | `api_member_sessions` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/sessions/register` | `api_register_member_session` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/sessions/revoke-all` | `api_revoke_all_member_sessions` | `routers.phase2_router` |
| POST | `/api/me/{tsap_id}/sessions/{session_id}/revoke` | `api_revoke_single_session` | `routers.phase2_router` |
| POST | `/api/media/{tsap_id}/inspect` | `api_inspect_media` | `routers.enterprise_router` |
| GET | `/api/meta/castes` | `api_meta_castes` | `main` |
| GET | `/api/meta/home-stats` | `api_meta_home_stats` | `main` |
| GET | `/api/meta/religions` | `api_meta_religions` | `main` |
| GET | `/api/meta/subcastes` | `api_meta_subcastes` | `main` |
| GET | `/api/moderation/queue` | `api_moderation_queue` | `main` |
| POST | `/api/moderation/resolve/{report_id}` | `api_moderation_resolve` | `main` |
| GET | `/api/offers/active` | `api_offers_active` | `main` |
| GET | `/api/og/porutham/{bride}/{groom}.png` | `api_og_porutham` | `main` |
| GET | `/api/og/porutham/{pair_slug}` | `api_og_porutham_slug` | `main` |
| GET | `/api/og/profile/{tsap_id}` | `api_og_profile_alias` | `main` |
| GET | `/api/og/profile/{tsap_id}.png` | `api_og_profile` | `main` |
| GET | `/api/og/site` | `api_og_site_alias` | `main` |
| GET | `/api/og/site.png` | `api_og_site` | `main` |
| GET | `/api/orgs` | `api_list_orgs` | `routers.enterprise_router` |
| GET | `/api/orgs/{slug}` | `api_get_org_portal` | `routers.enterprise_router` |
| POST | `/api/otp/send` | `otp_send` | `main` |
| POST | `/api/otp/verify` | `otp_verify` | `main` |
| GET | `/api/owner/summary` | `api_owner_summary` | `main` |
| POST | `/api/pay/claim` | `api_pay_claim` | `main` |
| GET | `/api/pay/config` | `api_pay_config` | `main` |
| POST | `/api/pay/order` | `api_pay_order` | `main` |
| GET | `/api/pay/qr/{order_id}` | `api_pay_qr_alias` | `main` |
| GET | `/api/pay/qr/{order_id}.png` | `api_pay_qr_png` | `main` |
| GET | `/api/pay/status/{order_id}` | `api_pay_status` | `main` |
| POST | `/api/pay/verify` | `api_pay_verify` | `main` |
| POST | `/api/pay/webhook` | `api_pay_webhook` | `main` |
| POST | `/api/pay/webhook/ccavenue` | `api_pay_webhook_ccavenue` | `main` |
| POST | `/api/pay/webhook/phonepe` | `api_pay_webhook_phonepe` | `main` |
| POST | `/api/payment/webhook` | `payment_webhook` | `main` |
| GET | `/api/payments/{tsap_id}/receipts` | `api_member_receipts` | `routers.ecosystem_router` |
| POST | `/api/photo/access/request` | `api_photo_access_request` | `routers.ecosystem_router` |
| POST | `/api/photo/access/respond` | `api_photo_access_respond` | `routers.ecosystem_router` |
| POST | `/api/photo/access/signed-url` | `api_photo_signed_url` | `routers.ecosystem_router` |
| GET | `/api/photo/access/{tsap_id}` | `api_photo_access_list` | `routers.ecosystem_router` |
| GET | `/api/photo/status/{tsap_id}` | `photo_status` | `main` |
| POST | `/api/photo/upload` | `photo_upload` | `main` |
| GET | `/api/plans` | `plans_endpoint` | `main` |
| GET | `/api/platform/stats` | `api_platform_stats` | `main` |
| GET | `/api/porutham` | `porutham_by_id` | `main` |
| POST | `/api/porutham` | `porutham_raw` | `main` |
| POST | `/api/profile/complete-bonus/{tsap_id}` | `complete_bonus` | `main` |
| GET | `/api/profile/preferences` | `get_partner_preferences` | `main` |
| POST | `/api/profile/preferences` | `save_partner_preferences` | `main` |
| POST | `/api/profile/update` | `update_user_profile` | `main` |
| GET | `/api/profile/{tsap_id}` | `get_user_profile_for_edit` | `main` |
| POST | `/api/profile/{tsap_id}/delete` | `delete_user_account` | `main` |
| GET | `/api/profile/{tsap_id}/quality` | `profile_quality` | `main` |
| POST | `/api/profile/{tsap_id}/restore` | `restore_profile_visibility` | `main` |
| GET | `/api/profiles/{tsap_id}/similar` | `similar_profiles` | `main` |
| GET | `/api/promo/apply` | `api_promo_apply` | `main` |
| GET | `/api/public/window` | `public_window` | `main` |
| POST | `/api/publish/digest` | `publish_digest` | `main` |
| GET | `/api/publish/log` | `publish_log_endpoint` | `main` |
| POST | `/api/publish/now/{tsap_id}` | `publish_now` | `main` |
| POST | `/api/publish/preview` | `publish_preview` | `main` |
| GET | `/api/publish/status` | `publish_status_endpoint` | `main` |
| POST | `/api/push/notify/{tsap_id}` | `push_notify` | `main` |
| POST | `/api/push/subscribe` | `push_subscribe` | `main` |
| POST | `/api/push/unsubscribe` | `push_unsubscribe` | `main` |
| GET | `/api/push/vapid` | `push_vapid` | `main` |
| GET | `/api/ready` | `api_ready` | `main` |
| GET | `/api/recently-viewed/{viewer_id}` | `recently_viewed_profiles` | `main` |
| POST | `/api/referral/click/{code}` | `referral_click` | `main` |
| GET | `/api/referral/earnings-card` | `referral_earnings_card_public` | `main` |
| GET | `/api/referral/leaderboard` | `leaderboard` | `main` |
| GET | `/api/referral/lookup` | `referral_lookup` | `main` |
| POST | `/api/referral/partner/click/{pid}` | `referral_partner_click` | `main` |
| POST | `/api/referral/partner/payout` | `referral_partner_payout` | `main` |
| POST | `/api/referral/partner/register` | `referral_partner_register` | `main` |
| GET | `/api/referral/partner/{pid}` | `referral_partner_public` | `main` |
| POST | `/api/referral/partner/{pid}/auth` | `referral_partner_auth` | `main` |
| GET | `/api/referral/partner/{pid}/private` | `referral_partner_private` | `main` |
| POST | `/api/referral/payout` | `referral_payout` | `main` |
| GET | `/api/referral/terms` | `referral_terms` | `main` |
| GET | `/api/referral/validate/{code}` | `referral_validate` | `main` |
| GET | `/api/referral/{identity}/campaigns` | `creator_campaign_list` | `main` |
| POST | `/api/referral/{identity}/campaigns` | `creator_campaign_create` | `main` |
| POST | `/api/referral/{identity}/campaigns/{campaign_id}/status` | `creator_campaign_status` | `main` |
| GET | `/api/referral/{tsap_id}` | `referral_home` | `main` |
| GET | `/api/referral/{tsap_id}/earnings` | `referral_earnings` | `main` |
| GET | `/api/referral/{tsap_id}/fraud-check` | `referral_fraud_check` | `main` |
| GET | `/api/referral/{tsap_id}/insights` | `referral_insights_api` | `main` |
| POST | `/api/referral/{tsap_id}/invite` | `referral_invite_create` | `main` |
| GET | `/api/referral/{tsap_id}/invites` | `referral_invites` | `main` |
| GET | `/api/referral/{tsap_id}/payouts` | `referral_payouts` | `main` |
| GET | `/api/referral/{tsap_id}/poster` | `api_referral_poster_alias` | `main` |
| GET | `/api/referral/{tsap_id}/poster.png` | `referral_poster` | `main` |
| GET | `/api/referral/{tsap_id}/rewards-wallet` | `referral_rewards_wallet` | `main` |
| GET | `/api/referral/{tsap_id}/share-kit` | `referral_share` | `main` |
| GET | `/api/referral/{tsap_id}/wallet` | `referral_wallet` | `main` |
| GET | `/api/referral/{tsap_id}/wallet.csv` | `referral_wallet_csv` | `main` |
| POST | `/api/refunds/request` | `api_request_refund` | `routers.enterprise_router` |
| GET | `/api/refunds/{tsap_id}` | `api_member_refunds` | `routers.enterprise_router` |
| POST | `/api/register` | `register` | `main` |
| GET | `/api/remarriage/profiles` | `api_second_marriage_profiles` | `main` |
| POST | `/api/report` | `api_report` | `main` |
| GET | `/api/review-links/{token}` | `api_resolve_public_review_link` | `routers.phase2_router` |
| POST | `/api/review-links/{token}/feedback` | `api_submit_review_link_feedback` | `routers.phase2_router` |
| POST | `/api/safety/appeal` | `api_submit_appeal` | `routers.ecosystem_router` |
| GET | `/api/safety/appeals/{tsap_id}` | `api_member_appeals` | `routers.ecosystem_router` |
| GET | `/api/safety/tips` | `api_safety_tips` | `main` |
| POST | `/api/save` | `toggle_save` | `main` |
| POST | `/api/saved-searches` | `saved_search_create` | `main` |
| GET | `/api/saved-searches/{tsap_id}` | `saved_search_list` | `main` |
| POST | `/api/saved-searches/{tsap_id}/alerts` | `saved_search_alerts` | `main` |
| DELETE | `/api/saved-searches/{tsap_id}/{search_id}` | `saved_search_delete` | `main` |
| PUT | `/api/saved-searches/{tsap_id}/{search_id}` | `saved_search_update` | `main` |
| GET | `/api/saved/{tsap_id}` | `saved_list` | `main` |
| POST | `/api/saved/{tsap_id}/{saved_id}/note` | `saved_note_set` | `main` |
| GET | `/api/search` | `advanced_search` | `main` |
| GET | `/api/search/{tsap_id}` | `search_profile` | `main` |
| GET | `/api/second-marriage/profiles` | `api_second_marriage_profiles` | `main` |
| GET | `/api/security/posture` | `security_posture_endpoint` | `main` |
| GET | `/api/share/kit/{tsap_id}` | `api_share_kit` | `main` |
| GET | `/api/showcase` | `showcase_public` | `main` |
| GET | `/api/showcase/caste` | `api_featured_caste_showcase` | `main` |
| GET | `/api/smart-alerts` | `smart_matches_alerts` | `main` |
| GET | `/api/spotlight/active` | `spotlight_active` | `main` |
| POST | `/api/spotlight/apply` | `spotlight_apply` | `main` |
| GET | `/api/spotlight/rates` | `spotlight_rates` | `main` |
| GET | `/api/spotlight/today` | `spotlight_active` | `main` |
| POST | `/api/spotlight/track/{promo_id}` | `spotlight_track` | `main` |
| GET | `/api/stats` | `api_platform_stats` | `main` |
| GET | `/api/status` | `api_public_system_status` | `routers.enterprise_router` |
| GET | `/api/stories` | `stories_list` | `main` |
| GET | `/api/stories/prompt` | `story_prompt` | `main` |
| POST | `/api/stories/submit` | `story_submit` | `main` |
| POST | `/api/stories/{story_id}/like` | `story_like` | `main` |
| POST | `/api/streak/claim` | `streak_claim` | `main` |
| GET | `/api/streak/{tsap_id}` | `streak_get` | `main` |
| POST | `/api/support-bot/chat` | `api_bot_chat` | `routers.support_bot_router` |
| GET | `/api/support-bot/config` | `api_bot_config` | `routers.support_bot_router` |
| POST | `/api/support-bot/delete` | `api_bot_delete` | `routers.support_bot_router` |
| POST | `/api/support-bot/escalate` | `api_bot_escalate` | `routers.support_bot_router` |
| POST | `/api/support-bot/feedback` | `api_bot_feedback` | `routers.support_bot_router` |
| GET | `/api/support/faq` | `support_faq` | `main` |
| POST | `/api/support/tickets` | `api_create_support_ticket` | `routers.ecosystem_router` |
| GET | `/api/support/tickets/{tsap_id}` | `api_member_support_tickets` | `routers.ecosystem_router` |
| GET | `/api/system/health` | `system_health` | `main` |
| GET | `/api/templates/interest` | `interest_template_list` | `main` |
| GET | `/api/top-matches` | `api_top_matches_default` | `main` |
| GET | `/api/top-matches/{tsap_id}` | `api_top_matches` | `main` |
| POST | `/api/track` | `api_track` | `main` |
| GET | `/api/trust/board` | `trust_board` | `main` |
| GET | `/api/trust/queue` | `api_trust_queue` | `main` |
| POST | `/api/unblock` | `api_unblock` | `main` |
| POST | `/api/unlock` | `api_unlock` | `main` |
| GET | `/api/unlocks/{viewer_id}` | `api_my_unlocks` | `main` |
| POST | `/api/user/delete-account` | `delete_user_account` | `main` |
| POST | `/api/user/restore-visibility` | `restore_profile_visibility` | `main` |
| GET | `/api/v2/bureaus/{bureau_id}/export` | `api_bureau_v2_export` | `routers.enterprise_router` |
| POST | `/api/v2/bureaus/{bureau_id}/settings` | `api_bureau_v2_settings` | `routers.enterprise_router` |
| GET | `/api/v2/search` | `api_search_v2` | `routers.enterprise_router` |
| GET | `/api/vendors` | `vendor_list` | `main` |
| GET | `/api/vendors/ads` | `vendor_ads` | `main` |
| GET | `/api/vendors/categories` | `vendor_categories` | `main` |
| GET | `/api/vendors/packages` | `vendor_packages` | `main` |
| POST | `/api/vendors/register` | `vendor_register` | `main` |
| GET | `/api/vendors/stats` | `vendor_stats_api` | `main` |
| GET | `/api/vendors/{vendor_id}` | `vendor_detail` | `main` |
| GET | `/api/vendors/{vendor_id}/campaigns` | `api_vendor_campaigns` | `main` |
| POST | `/api/vendors/{vendor_id}/campaigns` | `api_vendor_campaign_create` | `main` |
| POST | `/api/vendors/{vendor_id}/click` | `vendor_click` | `main` |
| GET | `/api/vendors/{vendor_id}/dashboard` | `vendor_dash` | `main` |
| GET | `/api/vendors/{vendor_id}/kit` | `vendor_share_kit` | `main` |
| GET | `/api/vendors/{vendor_id}/kit/poster.png` | `vendor_share_kit_poster` | `main` |
| POST | `/api/vendors/{vendor_id}/lead` | `vendor_lead_api` | `main` |
| GET | `/api/vendors/{vendor_id}/poster` | `vendor_poster_alias` | `main` |
| GET | `/api/vendors/{vendor_id}/poster.png` | `vendor_poster_png` | `main` |
| GET | `/api/vendors/{vendor_id}/promo` | `vendor_promo` | `main` |
| POST | `/api/vendors/{vendor_id}/quote` | `api_vendor_quote_request` | `routers.ecosystem_router` |
| GET | `/api/vendors/{vendor_id}/reviews` | `api_list_vendor_reviews` | `routers.ecosystem_router` |
| POST | `/api/vendors/{vendor_id}/reviews` | `api_submit_vendor_review` | `routers.ecosystem_router` |
| GET | `/api/verification/{tsap_id}` | `api_verification` | `main` |
| GET | `/api/verification/{tsap_id}/badges` | `api_member_badges` | `routers.ecosystem_router` |
| GET | `/api/verification/{tsap_id}/progress` | `api_verification_progress` | `main` |
| POST | `/api/verification/{tsap_id}/submit` | `api_submit_verification_evidence` | `routers.ecosystem_router` |
| POST | `/api/verify/request` | `api_verify_request` | `main` |
| POST | `/api/verify/selfie` | `verify_selfie` | `main` |
| POST | `/api/view` | `record_view` | `main` |
| GET | `/api/views/{tsap_id}` | `views_for` | `main` |
| POST | `/api/voice/upload` | `voice_upload` | `main` |
| GET | `/api/voice/{tsap_id}` | `voice_get` | `main` |
| GET | `/api/wa/dead` | `wa_dead` | `main` |
| POST | `/api/wa/dead/requeue` | `wa_dead_requeue` | `main` |
| POST | `/api/wa/pause` | `wa_pause` | `main` |
| POST | `/api/wa/reset_day` | `wa_reset_day` | `main` |
| POST | `/api/wa/resume` | `wa_resume` | `main` |
| GET | `/api/wa/status` | `wa_status` | `main` |
| GET | `/api/welcome-pack/{tsap_id}` | `welcome_pack_get` | `main` |
| POST | `/api/welcome-pack/{tsap_id}/resend` | `welcome_pack_resend` | `main` |
| GET | `/cards/{filename}` | `guarded_profile_card` | `main` |
| GET | `/docs` | `swagger_ui_html` | `fastapi.applications` |
| GET | `/docs/oauth2-redirect` | `swagger_ui_redirect` | `fastapi.applications` |
| GET | `/metrics` | `prometheus_metrics` | `main` |
| GET | `/openapi.json` | `openapi` | `fastapi.applications` |
| GET | `/photos/{filename}` | `guarded_profile_photo` | `main` |
| GET | `/redoc` | `redoc_html` | `fastapi.applications` |
| GET | `/voice/{filename}` | `guarded_voice_intro` | `main` |

## Frontend page routes

| Route |
|---|
| `/` |
| `/[...missing]` |
| `/about` |
| `/admin` |
| `/admin/photos` |
| `/biodata` |
| `/blog` |
| `/blog/[slug]` |
| `/bureau` |
| `/castes` |
| `/castes/[slug]` |
| `/channels` |
| `/compare` |
| `/contact/resolve` |
| `/control` |
| `/control/legacy` |
| `/control/login` |
| `/control/workspace` |
| `/districts` |
| `/en` |
| `/en/[...missing]` |
| `/en/about` |
| `/en/admin` |
| `/en/admin/photos` |
| `/en/biodata` |
| `/en/blog` |
| `/en/blog/[slug]` |
| `/en/bureau` |
| `/en/castes` |
| `/en/castes/[slug]` |
| `/en/channels` |
| `/en/compare` |
| `/en/contact/resolve` |
| `/en/control` |
| `/en/control/legacy` |
| `/en/control/login` |
| `/en/control/workspace` |
| `/en/districts` |
| `/en/events` |
| `/en/growth` |
| `/en/lagna-patrika` |
| `/en/login` |
| `/en/matches` |
| `/en/me` |
| `/en/muhurtham` |
| `/en/offline` |
| `/en/org/[slug]` |
| `/en/owner` |
| `/en/p/[slug]` |
| `/en/pelli-choopulu` |
| `/en/porutham` |
| `/en/pricing` |
| `/en/privacy` |
| `/en/public-preview` |
| `/en/r/[code]` |
| `/en/referral` |
| `/en/referral/register` |
| `/en/refund` |
| `/en/register` |
| `/en/requests` |
| `/en/review/[token]` |
| `/en/safety` |
| `/en/saved-searches` |
| `/en/search` |
| `/en/search/[id]` |
| `/en/second-marriage` |
| `/en/shortlist` |
| `/en/spotlight` |
| `/en/status` |
| `/en/stories` |
| `/en/terms` |
| `/en/vendors` |
| `/en/vendors/[id]` |
| `/en/vendors/campaign` |
| `/en/vendors/kit` |
| `/en/vendors/register` |
| `/en/verify` |
| `/events` |
| `/growth` |
| `/lagna-patrika` |
| `/login` |
| `/matches` |
| `/me` |
| `/muhurtham` |
| `/offline` |
| `/org/[slug]` |
| `/owner` |
| `/p/[slug]` |
| `/pelli-choopulu` |
| `/porutham` |
| `/pricing` |
| `/privacy` |
| `/public-preview` |
| `/r/[code]` |
| `/referral` |
| `/referral/register` |
| `/refund` |
| `/register` |
| `/requests` |
| `/review/[token]` |
| `/safety` |
| `/saved-searches` |
| `/search` |
| `/search/[id]` |
| `/second-marriage` |
| `/shortlist` |
| `/spotlight` |
| `/status` |
| `/stories` |
| `/terms` |
| `/vendors` |
| `/vendors/[id]` |
| `/vendors/campaign` |
| `/vendors/kit` |
| `/vendors/register` |
| `/verify` |
