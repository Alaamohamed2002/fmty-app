import json, pathlib
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8010"
OUT = pathlib.Path("/downloads/fmty-shots"); OUT.mkdir(parents=True, exist_ok=True)
R = {}
console = []


def shot(page, name, full=False):
    page.wait_for_timeout(700)
    page.screenshot(path=str(OUT / name), full_page=full)
    return name


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")

    # ---------- desktop ----------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ar-EG", color_scheme="dark")
    page = ctx.new_page()
    page.on("console", lambda m: console.append(("console", m.type, m.text)) if m.type == "error" else None)
    page.on("pageerror", lambda e: console.append(("pageerror", str(e))))

    page.goto(BASE + "/", wait_until="networkidle")
    R["landing_title"] = page.title()
    R["shots"] = [shot(page, "01-landing-desktop-dark.png")]
    R["theme_dark_shot"] = page.evaluate("document.documentElement.dataset.theme")
    lc = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ar-EG", color_scheme="light")
    lp = lc.new_page(); lp.goto(BASE + "/", wait_until="networkidle")
    R["shots"].append(shot(lp, "02-landing-desktop-light.png"))
    R["theme_light_shot"] = lp.evaluate("document.documentElement.dataset.theme")
    lp.goto(BASE + "/login/", wait_until="networkidle")
    R["shots"].append(shot(lp, "02b-login-desktop-light.png"))
    lc.close()

    page.goto(BASE + "/login/", wait_until="networkidle")
    R["shots"].append(shot(page, "03-login-desktop-dark.png"))
    R["tap_targets"] = {}
    for sel, label in [("#login-form [data-soon]", "forgot_password"),
                       ("#face-login a[data-flip='register']", "switch_to_register"),
                       ("#login-form button[type=submit]", "login_button")]:
        bb = page.locator(sel).bounding_box()
        R["tap_targets"][label] = {"w": round(bb["width"]), "h": round(bb["height"])}

    page.focus("#l-email")
    seen = []
    for _ in range(8):
        page.keyboard.press("Tab")
        seen.append(page.evaluate(
            "(document.activeElement.innerText||document.activeElement.id||document.activeElement.tagName).trim().slice(0,30)"))
    R["tab_order"] = seen

    page.click("#face-login a[data-flip='register']")
    page.wait_for_timeout(600)
    R["flip"] = {"url": page.url, "mode": page.get_attribute("#card", "data-mode"),
                 "register_visible": page.locator("#face-register").is_visible()}
    R["shots"].append(shot(page, "04-register-desktop-after-flip.png"))

    page.fill("#r-name", "آلاء محمد")
    page.fill("#r-email", "alaa@example.com")
    page.fill("#r-pw", "Fmty-2026-strong")
    page.click("label[for=r-teacher]")
    page.click("#reg-form button[type=submit]")
    page.wait_for_load_state("networkidle")
    R["duplicate_error"] = {
        "url": page.url,
        "message": page.inner_text("#r-email-m span:last-child").strip(),
        "aria_invalid": page.get_attribute("#r-email", "aria-invalid"),
        "name_kept": page.input_value("#r-name"),
        "role_kept": page.is_checked("#r-teacher"),
        "mode": page.get_attribute("#card", "data-mode"),
    }
    R["shots"].append(shot(page, "05-register-desktop-server-error.png"))

    page.fill("#r-email", "lolo.fmty@example.com")
    page.fill("#r-pw", "Fmty-2026-strong")
    with page.expect_navigation(wait_until="networkidle"):
        page.click("#reg-form button[type=submit]")
    R["after_register"] = {
        "url": page.url,
        "nav_name": page.inner_text(".util .quiet.hello").strip(),
        "logout_visible": page.locator(".nav-logout button").is_visible(),
        "login_link_count": page.locator("a.quiet[href='/login/']").count(),
    }
    R["shots"].append(shot(page, "06-landing-desktop-signed-in.png"))

    with page.expect_navigation(wait_until="networkidle"):
        page.click(".nav-logout button")
    R["after_logout"] = {
        "url": page.url,
        "login_link_count": page.locator("a.quiet[href='/login/']").count(),
        "hello_count": page.locator(".util .quiet.hello").count(),
    }
    R["shots"].append(shot(page, "07-landing-desktop-after-logout.png"))

    page.goto(BASE + "/login/", wait_until="networkidle")
    page.fill("#l-email", "LOLO.FMTY@example.com")
    page.fill("#l-pw", "Fmty-2026-strong")
    with page.expect_navigation(wait_until="networkidle"):
        page.click("#login-form button[type=submit]")
    R["after_login"] = {"url": page.url, "nav_name": page.inner_text(".util .quiet.hello").strip()}
    R["shots"].append(shot(page, "08-landing-desktop-signed-in-again.png"))

    ctx2 = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ar-EG", color_scheme="dark")
    p2 = ctx2.new_page()
    p2.goto(BASE + "/login/", wait_until="networkidle")
    p2.fill("#l-email", "lolo.fmty@example.com")
    p2.fill("#l-pw", "wrong-password-9")
    p2.click("#login-form button[type=submit]")
    p2.wait_for_load_state("networkidle")
    R["wrong_password"] = {"url": p2.url, "message": p2.inner_text(".notice.err").strip(),
                           "email_kept": p2.input_value("#l-email")}
    R["shots"].append(shot(p2, "09-login-desktop-wrong-password.png"))
    ctx2.close()

    # ---------- mobile ----------
    m = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                            is_mobile=True, has_touch=True, locale="ar-EG", color_scheme="dark")
    mp = m.new_page()
    mp.goto(BASE + "/", wait_until="networkidle")
    R["mobile"] = {"scroll_width": mp.evaluate("document.documentElement.scrollWidth")}
    R["shots"].append(shot(mp, "10-landing-mobile-dark.png"))

    mp.goto(BASE + "/login/", wait_until="networkidle")
    R["mobile"]["tap_targets"] = {}
    for sel, label in [("#login-form [data-soon]", "forgot_password"),
                       ("#face-login a[data-flip='register']", "switch_to_register")]:
        bb = mp.locator(sel).bounding_box()
        R["mobile"]["tap_targets"][label] = {"w": round(bb["width"]), "h": round(bb["height"])}
    R["shots"].append(shot(mp, "11-login-mobile.png"))

    mp.goto(BASE + "/register/", wait_until="networkidle")
    R["shots"].append(shot(mp, "12-register-mobile.png"))

    mp.fill("#r-name", "سارة")
    mp.fill("#r-email", "sara.fmty@example.com")
    mp.fill("#r-pw", "Fmty-2026-strong")
    with mp.expect_navigation(wait_until="networkidle"):
        mp.click("#reg-form button[type=submit]")
    R["mobile"]["after_register"] = {"url": mp.url,
                                     "scroll_width": mp.evaluate("document.documentElement.scrollWidth")}
    R["shots"].append(shot(mp, "13-landing-mobile-signed-in.png"))
    mp.click("#menu-btn"); mp.wait_for_timeout(400)
    R["mobile"]["menu_text"] = mp.inner_text("#menu-panel").strip().replace("\n", " | ")
    R["shots"].append(shot(mp, "14-landing-mobile-menu-signed-in.png"))

    m2 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                             is_mobile=True, has_touch=True, locale="ar-EG", color_scheme="dark")
    p3 = m2.new_page()
    p3.goto(BASE + "/register/", wait_until="networkidle")
    p3.fill("#r-name", "سارة")
    p3.fill("#r-email", "sara.fmty@example.com")
    p3.fill("#r-pw", "12345678")
    p3.click("#reg-form button[type=submit]")
    p3.wait_for_load_state("networkidle")
    R["mobile_error"] = {"message": p3.inner_text("#r-pw-m span:last-child").strip()}
    R["shots"].append(shot(p3, "15-register-mobile-server-error.png"))
    m2.close()

    R["console_errors"] = console
    browser.close()

print(json.dumps(R, ensure_ascii=False, indent=1))
