"""Run explicitly with local.ps1 test bank.browser. Requires Chrome or Playwright Chromium."""

import os
from base64 import b64encode
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch
from uuid import uuid4

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.cache import cache
from django.test import override_settings
from playwright.sync_api import expect, sync_playwright

from .models import GROUPS, Movement, Stock, Submission, User
from .services import adjust, decide, submit

SIZES = [
    (320, 568),
    (375, 812),
    (390, 844),
    (430, 932),
    (768, 1024),
    (1024, 768),
    (1366, 768),
    (1440, 900),
    (1920, 1080),
]
BASELINES = Path("docs/screenshots")


@override_settings(
    ALLOWED_HOSTS=["localhost", "127.0.0.1"],
    DEMO=True,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class BrowserTests(StaticLiveServerTestCase):
    reset_sequences = True

    def setUp(self):
        self.addCleanup(cache.clear)
        cache.clear()
        Stock.objects.bulk_create(
            [Stock(group=g) for g in GROUPS], ignore_conflicts=True
        )
        self.password = token_urlsafe(22)
        self.admin = User.objects.create_superuser(
            "review@example.invalid", self.password, first_name="Alex Rivera"
        )
        self.errors = []

    def start(self, *, capture=None, width=1366, height=768, motion=False):
        driver = sync_playwright().start()
        self.addCleanup(driver.stop)
        browser = driver.chromium.launch(
            channel=os.getenv("BROWSER_CHANNEL", "chrome") or None,
            args=["--disable-webgl"],
        )
        self.addCleanup(browser.close)
        size = {"width": width, "height": height}
        options = {}
        if capture and os.getenv("CAPTURE_DEMO") == "1":
            options = {
                "record_video_dir": ".local/recordings",
                "record_video_size": size,
            }
        self.page = browser.new_page(
            reduced_motion="no-preference" if motion else "reduce",
            locale="en-US",
            timezone_id="UTC",
            viewport=size,
            has_touch=width < 600,
            **options,
        )
        if options:
            self.addCleanup(self.export, self.page.video, capture)
        self.page.set_default_timeout(6000)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.on(
            "response",
            lambda response: (
                self.errors.append(response.url) if response.status >= 400 else None
            ),
        )
        self.addCleanup(self.page.context.close)

    def export(self, video, name):
        target = Path("docs/recordings")
        target.mkdir(exist_ok=True, parents=True)
        video.save_as(target / (name + ".webm"))
        video.delete()

    def still(self, name):
        if os.getenv("CAPTURE_DEMO") == "1":
            target = Path("docs/screenshots") / (name + ".png")
            if name in ("signup-password", "signup-review", "donation-review"):
                self.page.wait_for_timeout(430)
            self.page.screenshot(path=target)

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def visit(self, path):
        result = self.page.goto(self.live_server_url + path)
        self.assertEqual(result.status, 200, path)
        self.page.evaluate("document.fonts.ready.then(()=>true)")

    def login(self, email):
        self.visit("/login/")
        if os.getenv("CAPTURE_DEMO") == "1":
            self.page.wait_for_timeout(540)
            self.still("sign-in")
        self.page.fill("#id_username", email)
        self.page.fill("#id_password", self.password)
        self.post()
        expect(self.page).to_have_url(self.live_server_url + "/dashboard/")

    def advance(self):
        self.page.locator("main form .next").click()

    def post(self):
        self.page.locator("main form[method=post] button:visible").last.click()

    def signup(self, role):
        self.visit("/")
        self.page.locator(f'a[href="/signup/?role={role}"]').first.click()
        expect(self.page.locator("#id_role")).to_have_value(role)
        self.page.fill("#id_first_name", role.title())
        self.page.fill("#id_email", role + "@example.invalid")
        self.page.select_option("#id_group", "O+")
        self.advance()
        self.still("signup-password")
        self.page.fill("#id_password1", self.password)
        self.page.fill("#id_password2", self.password)
        self.advance()
        self.still("signup-review")
        self.post()
        expect(self.page.locator("#id_username")).to_be_visible()
        self.login(role + "@example.invalid")

    def fit(self):
        result = self.page.evaluate("""() => {
          const issues=[]
          if(document.documentElement.scrollWidth>innerWidth) issues.push("page")
          for(const node of document.querySelectorAll("input:not([type=hidden]), select, button, a:not(.skip), h1, summary, td, aside, dialog")) {
            const box=node.getBoundingClientRect()
            if(box.width && (box.left < -1 || box.right > innerWidth+1)) issues.push(node.outerHTML.slice(0,90))
          }
          return issues
        }""")
        self.assertFalse(result, (self.page.url, self.page.viewport_size, result))

    def screenshot(self, name):
        target = BASELINES / (name + ".png")
        self.page.evaluate("document.fonts.ready.then(()=>true)")
        self.page.mouse.move(0, 0)
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.environ.get("UPDATE_SHOTS") == "1":
            self.page.screenshot(path=target, animations="disabled")
            return
        images = [target.read_bytes(), self.page.screenshot(animations="disabled")]
        changes = self.page.evaluate(
            """async sources=>{
            const frames=await Promise.all(sources.map(async src=>{
                const img=new Image()
                img.src="data:image/png;base64,"+src
                await img.decode()
                const canvas=document.createElement("canvas")
                canvas.width=img.width
                canvas.height=img.height
                const ctx=canvas.getContext("2d")
                ctx.drawImage(img,0,0)
                return ctx.getImageData(0,0,img.width,img.height)
            }))
            const [a,b]=frames
            if(a.width!==b.width || a.height!==b.height) return 1
            let count=0
            for(let i=0;i<a.data.length;i+=4){
                if([0,1,2].some(c=>Math.abs(a.data[i+c]-b.data[i+c])>40)) count++
            }
            return count/(a.width*a.height)
        }""",
            [b64encode(img).decode() for img in images],
        )
        self.assertLess(changes, 0.012, name)

    def sweep(self, paths, shot):
        for path in paths:
            self.page.set_viewport_size(dict(width=1366, height=768))
            self.visit(path)
            if os.getenv("CHECK_AXE"):
                self.page.evaluate(
                    Path(".local/node_modules/axe-core/axe.min.js").read_text(
                        encoding="utf8"
                    )
                    + "\nvoid 0"
                )
                issues = self.page.evaluate(
                    """async () => (await axe.run({runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v=>[v.id,v.nodes[0].target,v.nodes[0].failureSummary])"""
                )
                if issues:
                    self.errors.append([path, issues])
            for width, height in SIZES:
                self.page.set_viewport_size({"width": width, "height": height})
                self.fit()
                if path == paths[0] and (
                    width == 1440 or (width == 390 and shot in ("home", "donor"))
                ):
                    self.screenshot(shot + ("-mobile" if width == 390 else ""))

    @patch(
        "bank.views.timezone.localdate",
        return_value=datetime(2026, 12, 2, tzinfo=timezone.utc).date(),
    )
    def test_layout(self, fixed_date):
        donor = User.objects.create_user(
            "layout@example.invalid",
            self.password,
            role="donor",
            first_name="Jamie Chen",
            group="O+",
        )
        patient = User.objects.create_user(
            "other@example.invalid",
            self.password,
            role="patient",
            first_name="Sam Reed",
            group="A+",
        )
        for group, count in zip(
            Stock.objects.order_by("pk"), [28, 8, 18, 3, 22, 6, 31, 4], strict=True
        ):
            adjust(self.admin, group, count, "Simulated opening balance", uuid4())
        for owner, kind, status in [
            (donor, "donation", "Approved"),
            (patient, "request", "Approved"),
            (donor, "request", "Rejected"),
            (donor, "donation", "Pending"),
            (patient, "request", "Pending"),
        ]:
            token = uuid4()
            submit(owner, kind, Stock.objects.get(pk=owner.group), 2, token)
            if status != "Pending":
                decide(
                    self.admin,
                    Submission.objects.get(token=token).pk,
                    status,
                    "Duplicate",
                )
        # Fixed dates keep the visual fixtures stable across midnight and year boundaries.
        submitted = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)
        reviewed = datetime(2026, 12, 2, 9, 0, tzinfo=timezone.utc)
        Movement.objects.filter(source__isnull=True).update(created=submitted)
        Movement.objects.filter(source__isnull=False).update(created=reviewed)
        Submission.objects.update(created=submitted)
        Submission.objects.exclude(status="Pending").update(decided=reviewed)
        record_id = Submission.objects.first().pk
        self.start()
        self.sweep(["/", "/login/", "/signup/", "/recover/"], "home")
        self.login(donor.email)
        self.sweep(
            [
                "/dashboard/",
                "/account/",
                "/account/password/",
                "/new/donation/",
                "/history/donation/",
                "/new/request/",
            ],
            "donor",
        )
        self.login(patient.email)
        self.sweep(["/dashboard/", "/history/request/"], "patient")
        self.login(self.admin.email)
        self.sweep(
            [
                "/dashboard/",
                "/inventory/",
                "/inventory/change/",
                "/history/request/",
                "/people/donor/",
                f"/person/{donor.pk}/",
                f"/record/{record_id}/",
            ],
            "admin",
        )

    def test_keyboard(self):
        self.start()
        page = self.page
        page.set_viewport_size({"width": 375, "height": 812})
        self.visit("/")
        self.assertTrue(
            page.evaluate("matchMedia('(prefers-reduced-motion:reduce)').matches")
        )
        self.assertEqual(
            page.locator(".hero img").evaluate(
                "el=>getComputedStyle(el).animationName"
            ),
            "none",
        )
        page.keyboard.press("Tab")
        expect(page.locator(".skip")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("main")).to_be_focused()
        page.locator(".toggle").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#navigation")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator(".toggle")).to_be_focused()
        page.locator("summary").first.focus()
        page.keyboard.press("Enter")
        expect(page.locator("details").first.locator("p")).to_be_visible()
        self.login(self.admin.email)
        page.locator(".toggle").click()
        page.locator('aside a[href="/inventory/"]').click()
        page.locator('a[href="/inventory/change/"]').first.click()
        page.select_option("#id_group", "O-")
        page.fill("#id_delta", "5")
        page.fill("#id_reason", "Synthetic count")
        self.post()
        expect(page.locator("dialog [autofocus]")).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()
        self.post()
        page.locator("dialog [value=yes]").click()
        expect(page.locator("table")).to_contain_text("Synthetic count")

    def test_member_tasks(self):
        person = User.objects.create_user(
            "member@example.invalid",
            self.password,
            role="donor",
            group="AB-",
            first_name="Lee",
        )
        for n in range(11):
            submit(person, "donation", Stock.objects.get(pk="AB-"), 1, uuid4())
        self.start()
        page = self.page
        self.login(person.email)
        page.locator('aside a[href="/history/donation/"]').click()
        page.select_option("select[name=group]", "AB-")
        page.select_option("select[name=sort]", "old")
        page.locator(".filters button").click()
        page.locator(".pages a").last.click()
        expect(page.locator("tbody tr")).to_have_count(1)
        page.locator('td a[href^="/record/"]').first.click()
        self.post()
        page.locator("dialog [value=yes]").click()
        expect(page.locator("main .state")).to_have_text("Cancelled")
        page.locator(".identity").click()
        page.fill("#id_first_name", "Rowan")
        self.post()
        expect(page.locator(".identity")).to_contain_text("Rowan")
        page.locator('main a[href="/account/password/"]').click()
        page.fill("#id_old_password", self.password)
        password = token_urlsafe(24)
        page.fill("#id_new_password1", password)
        page.fill("#id_new_password2", password)
        self.post()
        expect(page).to_have_url(self.live_server_url + "/account/")
        page.locator("aside form button").click()
        self.password = password
        self.login(person.email)
        page.locator("aside form button").click()
        page.locator('a[href="/login/"]').first.click()
        page.locator('a[href="/recover/"]').click()
        page.fill("#id_email", person.email)
        self.post()
        expect(page.locator("h1")).to_have_text("Check your email")

    def test_workflow(self):
        self.start(capture="forms-and-review", motion=True, height=940)
        page = self.page
        self.signup("donor")
        expect(page.locator(".empty").first).to_be_visible()
        page.locator('a[href="/new/donation/"]').first.click()
        page.fill("#id_units", "3")
        self.advance()
        self.still("donation-review")
        self.post()
        expect(page.locator("table")).to_contain_text("Pending")
        page.locator("aside form button").click()
        self.signup("patient")
        page.locator('a[href="/new/request/"]').first.click()
        page.select_option("#id_group", "O+")
        page.fill("#id_units", "2")
        self.advance()
        self.post()
        expect(page.locator("table")).to_contain_text("Pending")
        page.locator("aside form button").click()
        self.login(self.admin.email)
        for attempt, kind in enumerate(["request", "donation", "request"]):
            page.locator(f'aside a[href="/history/{kind}/"]').click()
            page.select_option("select[name=status]", "Pending")
            page.locator(".filters button").click()
            page.locator('td a[href^="/record/"]').first.click()
            page.select_option("#id_status", "Approved")
            self.post()
            page.locator("dialog [value=yes]").click()
            if kind == "request" and attempt == 0:
                expect(page.get_by_role("alert")).to_contain_text("Insufficient stock")
            else:
                expect(page.locator("main .state")).to_have_text("Approved")
        page.locator('aside a[href="/inventory/"]').click()
        expect(page.locator(".balances a").filter(has_text="O+")).to_contain_text(
            "1 unit"
        )
        page.locator('aside a[href="/people/donor/"]').click()
        page.fill("input[name=q]", "Donor")
        page.locator(".filters button").click()
        page.locator('a[href^="/person/"]').first.click()
        page.fill("#id_first_name", "Taylor")
        page.locator("form.filters button").click()
        expect(page.locator("h1")).to_have_text("Taylor")
        page.locator("aside form button").click()
        expect(page.locator(".hero")).to_be_visible()

    def at_intro(self, ms):
        # A page function avoids any string evaluation under the application's CSP.
        self.page.locator("#pulse").evaluate(
            """(el, target) => new Promise((done,fail)=>{
            const timeline=el.getAnimations()[0]
            function frame(){
                if(!el.isConnected || !timeline){fail(Error("Opening ended early"));return}
                if(timeline.currentTime>=target){done(true);return}
                requestAnimationFrame(frame)
            }
            frame()
        })""",
            ms,
        )

    def opening(self, width, height, shot):
        self.start(motion=True, width=width, height=height, capture=shot)
        page = self.page
        self.visit("/")
        self.assertTrue(
            page.evaluate("!document.createElement('canvas').getContext('webgl')")
        )
        pulse = page.locator("#pulse")
        expect(pulse).to_be_visible()
        self.assertTrue(
            page.evaluate(
                "getComputedStyle(document.documentElement).overflow==='hidden'"
            )
        )
        page.mouse.wheel(0, 700)
        self.assertEqual(page.evaluate("scrollY"), 0)
        self.at_intro(1040)
        self.still(shot + "-wave")
        self.at_intro(3050)
        self.still(shot + "-brand")
        for node in ("strong", ".seal span"):
            box = pulse.locator(node).bounding_box()
            self.assertLess(abs(box["x"] + box["width"] / 2 - width / 2), 1.2)
        self.assertTrue(
            page.evaluate(
                "getComputedStyle(document.documentElement).backgroundColor !== 'rgb(255, 255, 255)'"
            )
        )
        expect(pulse).to_have_count(0)
        expect(page.locator(".hero")).to_be_visible()
        self.assertFalse(
            page.evaluate("document.documentElement.classList.contains('opening')")
        )
        self.fit()
        page.wait_for_timeout(300)
        self.still(shot + "-home")
        image = page.locator(".hero img")
        self.assertGreater(image.evaluate("el=>el.naturalWidth"), 600)
        page.mouse.move(width * 0.78, height * 0.6)
        page.wait_for_timeout(380)
        page.locator(
            ".scroll:visible"
        ).first.click() if width > 900 else page.mouse.wheel(0, 580)
        page.wait_for_timeout(790)
        page.locator("#groups").scroll_into_view_if_needed()
        page.wait_for_timeout(900)
        for i in range(8):
            a = page.locator(".types a").nth(i)
            if width < 600:
                a.tap()
            else:
                a.click()
            expect(a).to_have_attribute("aria-pressed", "true")
            expect(page.locator(".blood-sign strong")).to_have_text(a.inner_text())
            if i == 3:
                page.wait_for_timeout(320)
                self.still(shot + "-explorer")
        expect(page.locator(".types [aria-pressed=true]")).to_have_count(1)
        self.assertEqual(
            page.locator(".hero .float").evaluate(
                "el=>getComputedStyle(el).animationPlayState"
            ),
            "paused",
        )

    def test_intro_desktop(self):
        self.opening(1440, 900, "intro-desktop")

    def test_intro_mobile(self):
        self.opening(390, 844, "intro-mobile")

    def test_skip_history_and_reduced_motion(self):
        self.start(motion=True)
        page = self.page
        self.visit("/")
        page.get_by_role("button", name="Skip intro").click()
        expect(page.locator("#pulse")).to_have_count(0)
        page.reload()
        expect(page.locator("#pulse")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#pulse")).to_have_count(0)
        page.locator('.mast a[href="/login/"]').first.click()
        expect(page.locator("#id_username")).to_be_visible()
        page.locator('a[href="/signup/"]').first.click()
        expect(page.locator(".progress-head")).to_be_visible()
        page.go_back()
        expect(page.locator("#id_username")).to_be_visible()
        page.go_forward()
        expect(page.locator("#id_role")).to_be_visible()
        page.locator(".brand").first.click()
        expect(page.locator("#pulse")).to_have_count(0)
        page.emulate_media(reduced_motion="reduce")
        page.reload()
        expect(page.locator("#pulse")).to_have_count(0)
        expect(page.locator(".hero")).to_be_visible()
        self.assertEqual(
            page.evaluate(
                "document.getAnimations().filter(a=>a.effect.getTiming().iterations===Infinity).length"
            ),
            0,
        )

    def test_portal_motion(self):
        group = Stock.objects.get(pk="O+")
        adjust(self.admin, group, 12, "Test count", uuid4())
        owner = User.objects.create_user(
            "movement@example.invalid", self.password, role="patient"
        )
        submit(owner, "request", group, 3, uuid4())
        decide(self.admin, Submission.objects.get().pk, "Approved")
        submit(owner, "request", group, 1, uuid4())
        self.start(motion=True, capture="inventory")
        page = self.page
        self.login(self.admin.email)
        page.wait_for_timeout(700)
        page.locator(".fold").click()
        expect(page.locator(".fold")).to_have_attribute("aria-expanded", "false")
        page.wait_for_timeout(360)
        page.locator(".fold").click()
        page.locator(".top .activity summary").click()
        expect(page.locator(".activity .popover a")).to_have_count(1)
        page.keyboard.press("Escape")
        page.locator(".user-menu summary").click()
        expect(page.locator(".user-menu .popover")).to_be_visible()
        page.keyboard.press("Escape")
        page.locator(".balances a").filter(has_text="O+").click()
        expect(page.locator(".balances [aria-current]")).to_contain_text("9 units")
        page.locator(".ledger nav a").nth(1).click()
        expect(page.locator(".plot a")).to_have_count(14)
        point = page.locator(".plot a").last
        expect(point).to_have_attribute("data-added", "12")
        expect(point).to_have_attribute("data-removed", "3")
        page.locator("#activity").evaluate(
            "section=>section.scrollIntoView({block:'center',behavior:'instant'})"
        )
        point.hover()
        expect(point.locator("span")).to_be_visible()
        page.wait_for_timeout(520)
        self.still("inventory-hover")
        point.click()
        expect(page.locator("#movements tbody tr")).to_have_count(2)
        page.wait_for_timeout(550)
        page.locator('aside a[href="/history/request/"]').click()
        page.locator("summary").filter(has_text="Request #").first.click()
        expect(page.locator("table details[open] time").first).to_be_visible()
        page.wait_for_timeout(270)
        page.locator(".filters [name=q]").fill("O+")
        page.select_option("select[name=sort]", "units")
        page.locator(".filters button").click()
        expect(page.locator("tbody tr")).to_have_count(2)
        page.wait_for_timeout(400)

    def test_drawer(self):
        adjust(self.admin, "B+", 8, "Training balance", uuid4())
        self.start(motion=True, width=390, height=844, capture="mobile-navigation")
        self.login(self.admin.email)
        page = self.page
        page.wait_for_timeout(650)
        page.locator(".toggle").tap()
        expect(page.locator("aside")).to_have_attribute("aria-modal", "true")
        self.assertTrue(page.locator("main").evaluate("node=>node.inert"))
        page.wait_for_timeout(780)
        self.still("mobile-menu")
        self.fit()
        page.keyboard.press("Escape")
        expect(page.locator(".toggle")).to_be_focused()
        page.locator(".toggle").tap()
        page.locator('aside [href="/inventory/"]').tap()
        expect(page.locator("main h1")).to_have_text("Inventory")
        page.wait_for_timeout(640)
        page.locator(".balances a").first.tap()
        page.wait_for_timeout(660)
        page.locator(".toggle").tap()
        page.wait_for_timeout(350)
        page.locator(".drawer-x").tap()
        self.assertFalse(page.locator("main").evaluate("node=>node.inert"))

    def test_guided_validation_and_replay(self):
        person = User.objects.create_user(
            "track@example.invalid", self.password, role="patient"
        )
        self.start()
        p = self.page
        self.visit("/signup/")
        self.advance()
        expect(p.locator("#id_first_name")).to_be_focused()
        p.fill("#id_first_name", "Test")
        p.fill("#id_email", "test@example.invalid")
        p.select_option("#id_group", "O-")
        self.advance()
        p.fill("#id_password1", self.password)
        p.fill("#id_password2", "mismatch")
        self.advance()
        expect(p.locator("#id_password2")).to_be_focused()
        p.fill("#id_password2", self.password)
        self.advance()
        expect(p.locator(".review")).not_to_contain_text(self.password)
        p.locator(".back").click()
        expect(p.locator("#id_password1")).to_have_value(self.password)
        p.locator(".back").click()
        expect(p.locator("#id_first_name")).to_have_value("Test")
        self.login(person.email)
        self.visit("/new/request/")
        p.select_option("#id_group", "AB+")
        p.fill("#id_units", "0")
        self.advance()
        expect(p.locator("#id_units")).to_be_focused()
        p.fill("#id_units", "7")
        self.advance()
        expect(p.locator(".review")).to_contain_text("AB+")
        p.locator(".back").click()
        expect(p.locator("#id_units")).to_have_value("7")
        self.advance()
        p.locator(".guided").evaluate(
            "form=>{form.requestSubmit();form.requestSubmit()}"
        )
        expect(p.locator("tbody tr")).to_have_count(1)
        expect(p.locator("td .state")).to_have_text("Pending")
        expect(p.locator("[role=status]").first).to_contain_text("Submitted")
        self.assertEqual(p.evaluate("localStorage.length + sessionStorage.length"), 0)
        p.locator('main [role=status] a[href^="/record/"]').click()
        expect(p.locator("h1")).to_contain_text("Request #")
        expect(p.locator("main .state")).to_have_text("Pending")

    def test_role_tour(self):
        donor = User.objects.create_user(
            "tour-d@example.invalid",
            self.password,
            role="donor",
            group="A+",
            first_name="Devon",
        )
        patient = User.objects.create_user(
            "tour-p@example.invalid",
            self.password,
            role="patient",
            group="O+",
            first_name="Robin",
        )
        for code, units in zip(GROUPS, (15, 4, 16, 2, 9, 5, 20, 11), strict=True):
            adjust(self.admin, code, units, "Training set", uuid4())
        for user, kind, units in [
            (donor, "donation", 3),
            (donor, "request", 2),
            (patient, "request", 1),
        ]:
            group = Stock.objects.get(pk=user.group)
            submit(user, kind, group, units, uuid4())
            decide(self.admin, Submission.objects.first().pk, "Approved")
            submit(user, kind, group, units, uuid4())
        self.start(motion=True, capture="role-portals", width=1440, height=900)
        page = self.page
        for user, role in (
            (donor, "donor"),
            (patient, "patient"),
            (self.admin, "admin"),
        ):
            self.login(user.email)
            page.wait_for_timeout(700)
            self.fit()
            self.still("portal-" + role)
            page.locator(".activity summary").click()
            expect(page.locator(".activity .popover a").first).to_be_visible()
            page.wait_for_timeout(500)
            self.still("alerts-" + role)
            page.keyboard.press("Escape")
            page.locator("main table summary").first.click()
            page.locator("details[open] .timeline").first.scroll_into_view_if_needed()
            page.wait_for_timeout(420)
            self.still("tracking-" + role)
            if role != "admin":
                kind = "donation" if role == "donor" else "request"
                page.locator(f'aside a[href="/history/{kind}/"]').click()
                page.wait_for_timeout(500)
                page.locator("main summary").first.click()
                page.wait_for_timeout(550)
                self.still("history-" + role)
                page.locator('td a[href^="/record/"]').first.click()
                expect(page.locator("main h1")).to_be_visible()
                page.wait_for_timeout(470)
            page.locator("aside form button").click()
            expect(page.locator("#pulse")).to_have_count(0)
            page.wait_for_timeout(400)

    def test_script_free_completion(self):
        self.start()
        page = self.page.context.browser.new_page(
            java_script_enabled=False, viewport={"width": 375, "height": 812}
        )
        self.addCleanup(page.context.close)
        page.goto(self.live_server_url + "/")
        expect(page.locator("#pulse")).not_to_be_visible()
        page.locator(".types a").filter(has_text="AB+").first.click()
        expect(page.locator("#group-info")).to_contain_text("both A and B")
        page.locator('a[href="/signup/?role=donor"]').first.click()
        page.fill("#id_first_name", "Fallback")
        page.fill("#id_email", "fallback@example.invalid")
        page.select_option("#id_group", "B+")
        page.fill("#id_password1", self.password)
        page.fill("#id_password2", self.password)
        page.locator("main form button").click()
        page.fill("#id_username", "fallback@example.invalid")
        page.fill("#id_password", self.password)
        page.locator("main form button").click()
        page.locator('main a[href="/new/donation/"]').click()
        page.fill("#id_units", "1")
        page.locator("main form button").click()
        expect(page.locator("main tbody")).to_contain_text("Pending")
        page.locator("aside form button").click()
        expect(page.locator(".hero")).to_be_visible()

    def test_no_intro_during_ops_and_slow_motion_preference(self):
        self.start(motion=True)
        p = self.page
        self.visit("/")
        p.locator("#pulse a").click()
        expect(p.locator("#id_username")).to_be_visible()
        self.login(self.admin.email)
        expect(p.locator("#pulse")).to_have_count(0)
        p.locator("aside form button").click()
        expect(p.locator(".hero")).to_be_visible()
        expect(p.locator("#pulse")).to_have_count(0)
        p.reload()
        expect(p.locator("#pulse")).to_be_visible()
        p.emulate_media(reduced_motion="reduce")
        expect(p.locator("#pulse")).to_have_count(0)
        self.assertFalse(
            p.evaluate("document.documentElement.classList.contains('opening')")
        )
        self.assertTrue(
            p.evaluate(
                "getComputedStyle(document.querySelector('.hero img')).animationName==='none'"
            )
        )
        expect(p.locator(".hero h1")).to_be_visible()

    def test_ledger_keyboard_and_filter(self):
        for g in GROUPS:
            adjust(self.admin, g, 5, "Training entry", uuid4())
        self.start()
        self.login(self.admin.email)
        p = self.page
        p.locator(".ledger nav a").last.click()
        expect(p.locator(".plot a")).to_have_count(30)
        p.locator(".plot a").last.focus()
        self.assertEqual(
            p.locator(".plot a").first.evaluate(
                "el=>{const s=getComputedStyle(el);return [s.display,s.alignItems]}"
            ),
            ["grid", "end"],
        )
        expect(p.locator(".plot a").last.locator("span")).to_contain_text("+40")
        p.keyboard.press("ArrowLeft")
        expect(p.locator(".plot a").nth(28)).to_be_focused()
        p.keyboard.press("ArrowRight")
        p.keyboard.press("Enter")
        expect(p.locator("#movements tbody tr")).to_have_count(8)
        p.select_option("select[name=group]", "B+")
        p.locator(".filters button").click()
        expect(p.locator("#movements tbody tr")).to_have_count(1)
        p.set_viewport_size({"width": 320, "height": 568})
        self.fit()
        p.locator(".day-list summary").click()
        expect(p.locator(".day-list a")).to_have_count(30)
        self.fit()
