"""Exercise startup, navigation and turn-taking with controlled speech providers."""
import os

from playwright.sync_api import expect, sync_playwright

from pwa_smoke import BASE, REPLY_VOICE_STUB, SPEECH_STUB, speak

VOICE = '[data-action="voice-toggle"]:visible'
ANDROID_BRIDGE = """
window.SpeechRecognition = undefined;
window.webkitSpeechRecognition = undefined;
window.nativeMessages = [];
const channel = new MessageChannel();
channel.port1.onmessage = ({data}) => {
  window.nativeMessages.push(data);
  if (data === "capabilities") channel.port1.postMessage(JSON.stringify({inline: true}));
};
window.nativeSpeech = event => channel.port1.postMessage(JSON.stringify(event));
window.addEventListener("load", () => window.postMessage("kisan-native-v1", location.origin, [channel.port2]));
"""


def automatic_conversation(browser):
    page = browser.new_page(locale="en-IN", viewport={"width": 320, "height": 760}, is_mobile=True, has_touch=True)
    page.add_init_script(REPLY_VOICE_STUB + SPEECH_STUB)
    page.goto(BASE)
    page.wait_for_function("Boolean(window.testBrowserSpeech)")
    first = page.evaluate("window.testReplies[0]")
    assert first["text"].startswith("Hello. I’m Kisan Mitra")
    expect(page.locator(VOICE)).to_have_attribute("data-listening", "true")
    expect(page.locator('[data-action="handsfree"], [data-action="mic"]')).to_have_count(0)

    speak(page, "Open Crop Doctor")
    expect(page.locator("h1")).to_have_text("Crop Doctor")
    speak(page, "My rice leaves have brown spots")
    replies = page.locator(".assistant-message")
    expect(replies.first).to_contain_text("How many days")
    speak(page, "Three days")
    expect(replies.last).to_contain_text("blast")

    speak(page, "Open camera")
    expect(page.get_by_role("dialog")).to_be_visible()
    assert page.evaluate("window.testBrowserSpeech === null")
    page.locator('dialog [data-action="close"]').click()
    speak(page, "Show previous conversations")
    expect(page.locator(".history-row")).to_have_count(1)
    speak(page, "Go back")
    expect(page.locator(".launcher")).to_be_visible()

    page.wait_for_function("Boolean(window.testBrowserSpeech)")
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', {configurable: true, value: true});
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    assert page.evaluate("window.testBrowserSpeech === null")
    page.evaluate("""() => {
        delete document.hidden;
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    speak(page, "Stop listening")
    expect(page.locator(VOICE)).to_have_attribute("aria-pressed", "false")
    assert page.evaluate("window.testBrowserSpeech === null")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.close()


def localized_launches(browser):
    for locale, lang, greeting in [("te-IN", "te", "నమస్కారం రవి గారూ."), ("hi-IN", "hi", "नमस्ते।")]:
        context = browser.new_context(locale=locale)
        if lang == "te":
            profile = {"name": "రవి", "language": lang, "acres": 2}
            assert context.request.post(BASE + "/api/farm-profile", data={"profile": profile, "revision": 0}).ok
        page = context.new_page()
        page.add_init_script(REPLY_VOICE_STUB + SPEECH_STUB)
        page.goto(BASE)
        expect(page.locator("html")).to_have_attribute("lang", lang)
        page.wait_for_function("Boolean(window.testBrowserSpeech)")
        first = page.evaluate("window.testReplies[0]")
        assert first["text"].startswith(greeting) and first["lang"] == locale, first
        assert page.evaluate("window.testRecognitionLocales") == [locale]
        context.close()


def inline_android(browser):
    page = browser.new_page(locale="en-IN")
    page.add_init_script(REPLY_VOICE_STUB + ANDROID_BRIDGE)
    page.goto(BASE)
    page.wait_for_function("window.nativeMessages.includes('en-IN')")
    assert page.evaluate("window.nativeMessages.slice(0, 3)") == ["ready", "capabilities", "en-IN"]
    expect(page.locator(VOICE)).to_have_attribute("data-listening", "false")
    page.evaluate("window.nativeSpeech({listening: true})")
    expect(page.locator(VOICE)).to_have_attribute("data-listening", "true")
    page.evaluate("window.nativeSpeech({text: 'My rice leaves have brown spots'})")
    expect(page.locator(".assistant-message")).to_contain_text("How many days")
    page.wait_for_function("window.nativeMessages.filter(message => message === 'en-IN').length === 2")
    page.locator(VOICE).click()
    page.wait_for_function("window.nativeMessages.at(-1) === 'cancel'")
    expect(page.locator(VOICE)).to_have_attribute("aria-pressed", "false")
    page.close()


def gesture_required(browser):
    page = browser.new_page(locale="en-IN")
    page.add_init_script(REPLY_VOICE_STUB + SPEECH_STUB)
    page.goto(BASE)
    expect(page.locator(VOICE)).to_have_attribute("aria-label", "Tap to start voice")
    assert page.evaluate("window.testReplies.length") == 0
    page.locator('[data-action="quick-ask"]').click()
    speak(page, "Open My Farm")
    expect(page.locator("h1")).to_have_text("My Farm")
    expect(page.locator(VOICE)).to_have_attribute("data-listening", "true")
    for _ in range(3):
        speak(page, None)
    expect(page.locator(VOICE)).to_have_attribute("aria-label", "Resume voice")
    page.get_by_role("button", name="Home", exact=True).click()
    expect(page.locator(VOICE)).to_have_attribute("data-listening", "true")
    page.close()


def run():
    channel = os.getenv("CHROME_CHANNEL", "chrome")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=channel, args=["--autoplay-policy=no-user-gesture-required"])
        automatic_conversation(browser)
        localized_launches(browser)
        inline_android(browser)
        browser.close()
        browser = pw.chromium.launch(channel=channel, args=["--autoplay-policy=document-user-activation-required"])
        gesture_required(browser)
        browser.close()
    print("Hands-free: startup in three languages, personalized greeting, navigation, follow-up, Android messaging, privacy pause and one-tap browser activation passed.")


if __name__ == "__main__":
    run()
