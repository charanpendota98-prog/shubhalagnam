"""Guardrails for user-facing compatibility, verification, and promotion copy."""
from __future__ import annotations

import asyncio
import contextlib
import io
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import interest

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# Offer copy: one rule, every surface a person reads.
# ---------------------------------------------------------------------------
# Paid checkout has not opened, so a plan price in copy is an offer the site
# cannot honour; and once the membership switch flips, the ladder stops being the
# paid product at all, so the same copy would be wrong again. A page shows a
# price nobody can buy. A message to someone's phone promises it and leaves them
# with nothing to click, which is worse.
#
# Two scopes, one list. Adding a surface means adding a line here, not a third
# block that never sees the others.
#
# Deliberately not forbidden, because these are not offers: the ladder in the
# catalogue (backend/interest.py and the /api/plans payload), the referral rule's
# "at least ₹99" qualifying threshold, the refund policy's "paid ₹99 or more", and
# the boost pack prices, which match BOOST_PACKS.
PAGE_OFFER_FILES = {
    "frontend/src/app/(telugu)/register/page-client.tsx": (),
    "frontend/src/app/(telugu)/channels/page-client.tsx": (),
    "frontend/src/app/(telugu)/castes/[slug]/caste-client.tsx": (),
    "frontend/src/app/(telugu)/castes/[slug]/page.tsx": (),
    "frontend/src/lib/caste-metadata.ts": (),
    "frontend/src/app/(telugu)/r/[code]/page.tsx": (),
    "frontend/src/app/(telugu)/search/[id]/ProfileView.tsx": (),
    "frontend/src/app/(telugu)/stories/page.tsx": (),
    "frontend/src/app/(telugu)/pricing/page.tsx": (),
    "frontend/src/components/CinematicHero.tsx": (),
    "frontend/src/components/RouteFrame.tsx": (),
    "frontend/src/components/SiteFooter.tsx": (),
    "frontend/src/components/WhyChooseUs.tsx": (),
    "frontend/src/components/StaticLocaleShell.tsx": (),
    "frontend/src/lib/metadata-i18n.ts": (),
    "frontend/src/lib/faq-facts.mjs": (),
    "frontend/src/lib/page-faq.mjs": (),
}
# The strings a re-introduced ladder offer would print on a page.
PAGE_FORBIDDEN = (
    "₹99 →", "₹99 for a match", "₹99 Sambandham", "₹99 matrimony",
    "From ₹99", "start at ₹99", "starts at ₹99", "starting at ₹99",
    "₹99 నుంచి", "₹99 నుండి", "₹99 కు", "₹99 సంబంధం",
)

# Outbound: channel welcome, WhatsApp, in-app FAQ and the welcome pack. These
# reach a person's phone, so the list is per file and tighter.
OUTBOUND_FORBIDDEN = {
    "backend/main.py": (
        "₹99 pay", "₹99 plan లో", "₹99 తో 5", "₹99 నుంచి",
        "₹99 ఎందుకు ఇవ్వాలి", "₹99 → 5 profiles", "₹99 స్వాగతం ప్లాన్",
    ),
    "backend/channel_content.py": ("₹99",),
    "backend/channels_config.py": ("₹99 సం",),
    "backend/advanced11.py": ("₹99 ఎందుకు", "₹99 → 5 ఆసక్తి"),
    "backend/credits.py": ("₹99 plan",),
    "backend/welcome_pack.py": ("₹99",),
}

# Every replacement, pinned, so a reword cannot quietly restore a price.
PINNED_OFFER_COPY = {
    "frontend/src/app/(telugu)/register/page-client.tsx": (
        "the first 3 interest requests are free", "నమోదు ఉచితం"),
    "frontend/src/app/(telugu)/channels/page-client.tsx": (
        "First 3 interest requests free • external link availability",),
    "frontend/src/app/(telugu)/castes/[slug]/caste-client.tsx": (
        "Paid plan prices are on the pricing page", "First 3 requests free"),
    "frontend/src/lib/caste-metadata.ts": (
        "Plan prices are on the pricing page",),
    "frontend/src/app/(telugu)/r/[code]/page.tsx": (
        "plan prices are on the pricing page", "Start free"),
    "frontend/src/app/(telugu)/search/[id]/ProfileView.tsx": (
        "Plans and prices are on the pricing page", "ప్లాన్లు, ధరలు"),
    "frontend/src/app/(telugu)/stories/page.tsx": (
        "paid plans and their prices are on the pricing page",),
    "frontend/src/app/(telugu)/pricing/page.tsx": ('title: "Pricing & plans"',),
    "frontend/src/components/CinematicHero.tsx": (
        'pricePill: "First 3 interest requests free"',),
    "frontend/src/components/RouteFrame.tsx": (
        "Paid plans are listed on this page",),
    "frontend/src/components/SiteFooter.tsx": (
        "plans and prices are on the pricing page",),
    "frontend/src/components/WhyChooseUs.tsx": (
        "Paid plans and their prices are listed on the pricing page",),
    "frontend/src/components/StaticLocaleShell.tsx": (
        "free matrimony registration",),
    "frontend/src/lib/metadata-i18n.ts": ('title: "Pricing & plans"',),
    "frontend/src/lib/faq-facts.mjs": (
        "payment is not open yet", "చెల్లింపు ఇంకా తెరవలేదు"),
    "frontend/src/app/(telugu)/requests/page-client.tsx": (
        "Payment is not open yet, so no plan can be bought today",),
    "frontend/src/lib/page-faq.mjs": (
        "where the checkout is not open yet", "priced separately from plans"),
    "backend/main.py": (
        "ప్లాన్ ధరలు ఇక్కడ చూడవచ్చు",                    # WhatsApp nudge
        "Paid plan ధరలు /pricing లో",                     # registration plan message
        "పెయిడ్ ప్లాన్ ధరలు /pricing లో",                 # next steps
        "Paid plan ధరలు ఎక్కడ ఉన్నాయి?",                  # in-app FAQ
        "ధరలు /pricing లో; చెల్లింపు ఇంకా తెరవలేదు",      # credits messages
    ),
    "backend/channel_content.py": (
        "plan prices on manavivaha.in/pricing", "ప్లాన్ ధరలు /pricing లో",
    ),
    "backend/channels_config.py": ("ప్లాన్ ధరలు manavivaha.in/pricing",),
    "backend/advanced11.py": ("Paid plan ధరలు ఎక్కడ చూడాలి?",),
    "backend/credits.py": ("పెయిడ్ ప్లాన్లు, ధరలు /pricing లో",),
    "backend/welcome_pack.py": (
        "Free registration includes the first 3 interest requests",
        "the paid checkout has not opened yet",
    ),
}


class CopyTruthTests(unittest.TestCase):
    def _interest_message(self, evidence: dict[str, bool]) -> str:
        requester = {
            "tsap_id": "TSAP-TEST-REQUESTER",
            "full_name": "Example Member",
            "age": 28,
            "gender": "Bride",
            "phone": "9876543210",
            "education": "BTech",
            "job": "Teacher",
            **evidence,
        }
        owner = {"tsap_id": "TSAP-TEST-OWNER"}
        return interest.interest_to_owner_text(
            requester, owner, {"request_id": "REQ-TEST-1"}
        )

    def test_interest_message_names_only_the_recorded_verification_check(self) -> None:
        expected = {
            "phone_verified": "Phone OTP check recorded",
            "selfie_verified": "Photo review recorded",
            "id_verified": "ID review recorded",
        }
        for evidence, phrase in expected.items():
            with self.subTest(evidence=evidence):
                message = self._interest_message({evidence: True})
                self.assertIn(phrase, message)
                self.assertNotIn("✅ Verified", message)
                self.assertNotIn("9876543210", message)

    def test_interest_message_does_not_imply_a_check_that_is_not_recorded(self) -> None:
        message = self._interest_message({})
        self.assertNotIn("Verified", message)
        self.assertNotIn("check recorded", message)

    def test_spotlight_and_plan_copy_has_no_unsupported_popularity_claim(self) -> None:
        paths = (
            ROOT / "frontend/src/app/(telugu)/spotlight/page-client.tsx",
            ROOT / "frontend/src/app/(telugu)/home-client.tsx",
            ROOT / "frontend/src/app/(telugu)/pricing/page-client.tsx",
            ROOT / "frontend/src/app/(telugu)/requests/page-client.tsx",
            ROOT / "frontend/src/app/(telugu)/vendors/page-client.tsx",
            ROOT / "frontend/src/app/(telugu)/bureau/page-client.tsx",
        )
        forbidden = ("most popular", "best seller", "best-seller", "best value", "fastest growing")
        for path in paths:
            text = path.read_text(encoding="utf-8").casefold()
            for claim in forbidden:
                with self.subTest(path=path.relative_to(ROOT), claim=claim):
                    self.assertNotIn(claim, text)

    def test_channel_welcome_instructions_do_not_show_an_example_member_id(self) -> None:
        text = (ROOT / "backend/channel_content.py").read_text(encoding="utf-8")
        self.assertIn("Members అందించిన profile వివరాలు", text)
        self.assertIn("member ID వెతకండి", text)
        self.assertNotIn("TSAP-F-2025-1042", text)

    def test_homepage_hero_is_concise_while_spotlights_disclose_review_scope(self) -> None:
        hero = (ROOT / "frontend/src/components/CinematicHero.tsx").read_text(encoding="utf-8")
        spotlight = (ROOT / "frontend/src/components/ProfilesOfTheDay.tsx").read_text(encoding="utf-8")
        growth = (ROOT / "frontend/src/components/HomeGrowth.tsx").read_text(encoding="utf-8")
        # The hero is a search-first stage now: one lead line, one price line and
        # three one-line facts. Long qualification sentences ("do not guarantee
        # identity") belong to the FAQ/safety pages, not above the fold. The one
        # qualification the hero MUST keep is the illustrative-artwork notice:
        # the CSS/SVG artwork is not a photograph of any member.
        self.assertNotIn("do not guarantee identity", hero)
        self.assertIn("Background artwork is illustrative only", hero)
        self.assertIn("సభ్యుల ప్రొఫైల్ ఫోటోలు కావు", hero)
        self.assertIn("member-submitted", spotlight)
        self.assertIn("does not independently verify", spotlight)
        # The teaser grid must disclose that these profiles come from members and that
        # we do not verify them. Assert the disclosure by meaning inside the teaser
        # section, not by one exact sentence: a reworded but honest section still
        # passes, a silently removed disclosure fails, and a claim of verification
        # fails in either wording.
        teaser = growth.split("export function TeaserStrip", 1)[1].split("export function ReligionsStrip", 1)[0]
        self.assertRegex(teaser, r"(?i)member[\s-]*submitted")
        self.assertRegex(teaser, r"(?i)not\s+independently\s+verified")
        for claim in ("real profiles", "verified profiles", "genuine profiles", "real people. real families"):
            self.assertNotIn(claim, teaser.casefold())
        self.assertNotIn("real, approved profiles", spotlight.casefold())
        self.assertNotIn("real people. real families", growth.casefold())

    def test_match_send_filter_names_the_recorded_check_evidence(self) -> None:
        text = (ROOT / "frontend/src/components/MatchSend.tsx").read_text(encoding="utf-8")
        self.assertIn("Recorded check (phone OTP / photo / ID)", text)
        self.assertIn("!x.is_verified", text)
        self.assertNotIn("✅ verified", text.casefold())

    def test_live_smoke_script_has_no_demo_login_or_mutating_flow(self) -> None:
        text = (ROOT / "backend/verify_live_flow.py").read_text(encoding="utf-8")
        for forbidden in (
            "/api/auth/demo-token", "/api/payment/webhook", "/api/vendors/register",
            "SMOKEUTR", "9848012345", "TSAP-F-2025-1042",
        ):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)
        self.assertIn("method=\"GET\"", text)
        self.assertIn("retired destructive smoke option", text)

        channel_smoke = (ROOT / "backend/test_channels.py").read_text(encoding="utf-8")
        self.assertIn('if os.getenv("ALLOW_READ_ONLY_TELEGRAM_CHECK") != "1"', channel_smoke)
        self.assertIn("if len(targets) != 2", channel_smoke)
        self.assertIn("getChatMember", channel_smoke)
        self.assertIn("READ_ONLY_METHODS", channel_smoke)
        self.assertNotIn("sendMessage", channel_smoke)
        self.assertNotIn("sendPhoto", channel_smoke)
        self.assertNotIn("load_dotenv", channel_smoke)

    def test_channel_smoke_default_does_not_read_token_or_make_network_request(self) -> None:
        import test_channels as channel_smoke

        getenv_calls: list[str] = []

        def fake_getenv(name: str, default: str | None = None) -> str | None:
            getenv_calls.append(name)
            return {"BOT_TOKEN": "not-a-real-token"}.get(name, default)

        with patch.object(channel_smoke.os, "getenv", side_effect=fake_getenv):
            with patch.object(channel_smoke.urllib.request, "urlopen") as urlopen:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(channel_smoke.main(), 0)
                urlopen.assert_not_called()
        self.assertEqual(getenv_calls, ["ALLOW_READ_ONLY_TELEGRAM_CHECK"])

    def test_channel_smoke_opt_in_uses_only_allowlisted_read_methods(self) -> None:
        import test_channels as channel_smoke

        calls: list[tuple[str, dict | None]] = []

        def fake_read(token: str, method: str, parameters: dict | None = None) -> dict:
            calls.append((method, parameters))
            if method == "getMe":
                return {"id": 42}
            if method == "getChat":
                return {"id": -1001234567890}
            if method == "getChatMember":
                return {"status": "administrator"}
            raise AssertionError(f"Unexpected Telegram method: {method}")

        env = {
            "ALLOW_READ_ONLY_TELEGRAM_CHECK": "1",
            "BOT_TOKEN": "test-token-only",
            "TEST_CHANNELS": "@first_test_channel,@second_test_channel",
        }
        with patch.dict(os.environ, env, clear=True):
            with patch.object(channel_smoke, "telegram_read", side_effect=fake_read):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(channel_smoke.main(), 0)
        self.assertEqual([method for method, _ in calls], [
            "getMe", "getChat", "getChatMember", "getChat", "getChatMember",
        ])
        with self.assertRaises(ValueError):
            channel_smoke.telegram_read("test-token-only", "sendMessage")

    def test_rewritten_test_guides_do_not_reuse_old_seed_or_payment_examples(self) -> None:
        for name in ("TEST-2-CHANNELS-NORMAL.md", "LOCAL-TEST-VS-ORACLE-DEPLOY.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for stale_value in ("LAK42", "98480xxxxx", "test123", "TSAP-F-2025-3561", "tsap123"):
                with self.subTest(file=name, stale_value=stale_value):
                    self.assertNotIn(stale_value.casefold(), text.casefold())
        channels = (ROOT / "TEST-2-CHANNELS-NORMAL.md").read_text(encoding="utf-8")
        self.assertIn("ALLOW_READ_ONLY_TELEGRAM_CHECK=1", channels)
        self.assertIn("dry run", channels.casefold())
        self.assertIn("send nothing", channels.casefold())
        self.assertIn("does not send messages", channels.casefold())

    def test_channel_registry_and_generators_do_not_store_or_guess_alternates(self) -> None:
        registry = (ROOT / "backend/channels_config.py").read_text(encoding="utf-8")
        setup = (ROOT / "backend/setup_channels.py").read_text(encoding="utf-8")
        create = (ROOT / "backend/create_channels.py").read_text(encoding="utf-8")
        master = (ROOT / "backend/gen_master_list.py").read_text(encoding="utf-8")
        admin_ui = (ROOT / "frontend/src/components/control/Dashboard.tsx").read_text(encoding="utf-8")
        self.assertNotIn('"fallbacks":', registry)
        self.assertNotIn('ch.get("fallbacks"', setup)
        self.assertNotIn('r["fallbacks"]', setup)
        self.assertNotIn('"fallbacks"', create)
        self.assertNotIn("fallback usernames", master.casefold())
        self.assertNotIn('|| "manavivaha"', admin_ui)
        self.assertIn("never probe guessed alternates", setup)

    def test_legacy_telegram_bot_does_not_create_fake_members_or_send_channel_posts(self) -> None:
        import telegram_bot as bot

        source = (ROOT / "backend/telegram_bot.py").read_text(encoding="utf-8")
        for forbidden in ("random.randint", "TSAP-F-2025-", 'session.get("caste", "Reddy")',
                          "message.contact.phone_number", "YOUR_BOT_TOKEN_HERE"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, source)

        class NeverSend:
            def __init__(self) -> None:
                self.calls = []

            async def send_message(self, *args, **kwargs):
                self.calls.append((args, kwargs))

            async def send_photo(self, *args, **kwargs):
                self.calls.append((args, kwargs))

        previous = bot.bot
        fake = NeverSend()
        bot.bot = fake
        try:
            result = asyncio.run(bot.post_to_channels(
                {"gender": "Bride", "state": "TS", "religion": "Hindu", "caste": "Reddy"},
                "TSAP-TEST-ONLY",
            ))
        finally:
            bot.bot = previous
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["posted"], [])
        self.assertFalse(fake.calls)
        self.assertFalse(result["external_status_checked"])

    def test_publish_and_whatsapp_integrations_are_disabled_by_default_even_with_a_bot_token(self) -> None:
        import publisher
        import wa_antiban

        with patch.dict(os.environ, {"BOT_TOKEN": "operator-test-token"}, clear=True):
            config = publisher.config()
            self.assertTrue(config["dry_run"])
            self.assertFalse(config["auto_post_on_approval"])
            self.assertFalse(wa_antiban.ENGINE.cfg()["enabled"])

        env = (ROOT / ".env.example").read_text(encoding="utf-8")
        for safe_setting in (
            "AUTO_POST_ON_REGISTER=false", "PUBLISH_DRY_RUN=true", "WA_ENABLED=false",
            "PAYMENTS_LIVE=false", "PAYMENT_AUTO_APPROVE=false", "DEMO_SEED_ENABLED=false",
        ):
            with self.subTest(setting=safe_setting):
                self.assertIn(safe_setting, env)
        for fake_value in ("123456:", "9198480", "140.245.216.16", "rzp_test_xxxx", "tsap123"):
            with self.subTest(fake_value=fake_value):
                self.assertNotIn(fake_value.casefold(), env.casefold())

    def test_no_surface_offers_a_plan_price(self) -> None:
        """Pages and outbound messages: neither may sell a plan price."""
        for rel in PAGE_OFFER_FILES:
            text = (ROOT / rel).read_text(encoding="utf-8")
            for claim in PAGE_FORBIDDEN:
                with self.subTest(scope="page", path=rel, claim=claim):
                    self.assertNotIn(claim, text)
        for rel, claims in OUTBOUND_FORBIDDEN.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            for claim in claims:
                with self.subTest(scope="outbound", path=rel, claim=claim):
                    self.assertNotIn(claim, text)

        for rel, phrases in PINNED_OFFER_COPY.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            for phrase in phrases:
                with self.subTest(scope="pinned", path=rel, phrase=phrase):
                    self.assertIn(phrase, text)

    def test_closed_checkout_form_and_qualifying_rules_are_kept(self) -> None:
        """The honest forms stay: the closed checkout stated on the credits page, and
        the referral and refund rules that name which past payment qualifies.

        The credits page said "shown for reference only" until 27 December. That is
        jargon a member has to decode, and it became the sentence the pricing page and
        the plan cards use: payment is not open yet, so no plan can be bought today.
        The claim the pin protects is unchanged - a reader can find out that the price
        cannot be paid today - so the pin follows the sentence, not the wording."""
        requests_page = (ROOT / "frontend/src/app/(telugu)/requests/page-client.tsx").read_text(encoding="utf-8")
        self.assertIn("Payment is not open yet, so no plan can be bought today", requests_page)
        self.assertIn("at least ₹99", (
            ROOT / "frontend/src/app/(telugu)/referral/referral-client.tsx").read_text(encoding="utf-8"))
        self.assertIn("paid ₹99 or more", (
            ROOT / "frontend/src/app/(telugu)/refund/page-client.tsx").read_text(encoding="utf-8"))

    def test_outbound_prices_match_the_tier_table(self) -> None:
        """A price quoted in outbound copy must be a price the catalogue holds.

        The spotlight FAQ once said "starts from ₹99" against a ₹149 cheapest
        tier, and no copy pin caught it because the number was never in the table
        to compare against. This compares instead of trusting.
        """
        import re as _re

        import advanced11
        import channel_content
        import channels_config
        import interest

        catalogue = {int(p["price"]) for p in interest.PLANS.values()}
        catalogue |= {int(b["price"]) for b in advanced11.BOOST_PACKS.values()}
        texts = {
            "welcome": channel_content.pinned_welcome("c_reddy_bride", channels_config.CHANNELS["c_reddy_bride"]),
            "rules": channel_content.rules_post("ts_bride"),
        }
        for name, text in texts.items():
            for amount in _re.findall(r"₹\s?(\d+)", text):
                with self.subTest(text=name, amount=amount):
                    self.assertIn(int(amount), catalogue)

if __name__ == "__main__":
    unittest.main()
