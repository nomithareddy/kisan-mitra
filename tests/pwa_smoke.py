"""Browser-provider, installable shell and offline-cache checks for default Compose."""
import os

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("KISAN_URL", "http://localhost:3000")
SPEECH_STUB = """
window.SpeechRecognition = class {
  start() {
    this.onstart();
    window.testBrowserSpeech = this;
  }
  stop() {
    const result = [{transcript: "My rice leaves have brown spots."}];
    result.isFinal = true;
    this.onresult({resultIndex: 0, results: [result]});
    this.onend();
  }
  abort() { this.onend?.(); }
};
window.webkitSpeechRecognition = undefined;
"""
REPLY_VOICE_STUB = """
window.testVoices = [
  {name: "Local English", lang: "en-IN", localService: true},
  {name: "Local Telugu", lang: "te-IN", localService: true},
  {name: "Samantha", lang: "en-US", localService: true},
  {name: "Geeta", lang: "te-IN", localService: true},
];
window.SpeechSynthesisUtterance = class {};
window.speechSynthesis.getVoices = () => window.testVoices;
window.speechSynthesis.speak = reply => {
  window.testReplyVoice = [reply.voice?.name, reply.lang];
  reply.onstart();
  setTimeout(reply.onend, 0);
};
"""


def run():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"))
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page.add_init_script(SPEECH_STUB + REPLY_VOICE_STUB)
        page.goto(BASE)
        expect(page.get_by_role("navigation", name="Navigation").locator("button")).to_have_count(5)
        expect(page.get_by_role("heading", name="Farm weather")).to_be_visible()
        page.wait_for_function("navigator.serviceWorker.controller?.state === 'activated'")
        assert page.request.get(BASE + "/manifest.webmanifest").json()["display"] == "standalone"
        speech = page.request.get(BASE + "/api/config").json()["speech"]
        assert not speech["transcribe"] and not speech["wispr"]
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        mic = page.locator(".mic:visible")
        mic.click()
        expect(mic).to_have_attribute("aria-pressed", "true")
        mic.click()
        expect(page.locator(".assistant-message")).to_contain_text("How many days")
        expect(page.locator("[data-action='replay']")).to_be_visible()
        assert page.evaluate("window.testReplyVoice") == ["Samantha", "en-US"]
        page.locator('.topbar [data-action="language"]').click()
        page.locator('[data-code="te"]').click()
        assert page.evaluate("window.testReplyVoice") == ["Geeta", "te-IN"]
        page.evaluate("window.testVoices = []")
        with page.expect_response(lambda res: res.url.endswith("/api/speech")) as speech_fallback:
            page.locator("[data-action='replay']").click()
        assert speech_fallback.value.ok
        assert speech_fallback.value.headers["content-type"] == "audio/mpeg"
        assert len(speech_fallback.value.body()) > 1000
        cache_keys = page.evaluate("""async () => {
          const cache = await caches.open((await caches.keys()).find(key => key.startsWith('kisan-shell-')));
          return (await cache.keys()).map(item => new URL(item.url).pathname);
        }""")
        assert "/" in cache_keys and not any(key.startswith("/api/") for key in cache_keys), cache_keys
        context.set_offline(True)
        page.reload()
        expect(page.locator("#hero-title")).to_be_visible()
        context.close()

        page = browser.new_page()
        page.add_init_script("window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;")
        page.goto(BASE)
        page.locator(".mic:visible").click()
        expect(page.get_by_role("alert")).to_contain_text("Microphone speech is unavailable")
        browser.close()
    print("Default PWA: navigation, browser microphone, reply voice selection, keyless audio, install manifest and offline cache passed.")


if __name__ == "__main__":
    run()
