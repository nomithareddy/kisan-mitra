"""Browser-provider, installable shell and offline-cache checks for default Compose."""
import os

from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("KISAN_URL", "http://localhost:3000")
SPEECH_STUB = """
window.testRecognitionLocales = [];
window.SpeechRecognition = class {
  start() {
    window.testBrowserSpeech = this;
    window.testRecognitionLocales.push(this.lang);
    this.onstart();
  }
  deliver(transcript) {
    window.testBrowserSpeech = null;
    if (transcript) {
      const result = [transcript].flat().slice(0, this.maxAlternatives || 1).map(text => ({transcript: text}));
      result.isFinal = true;
      this.onresult({resultIndex: 0, results: [result]});
    }
    this.onend();
  }
  abort() {
    if (window.testBrowserSpeech === this) window.testBrowserSpeech = null;
    this.onend?.();
  }
};
window.webkitSpeechRecognition = undefined;
"""
REPLY_VOICE_STUB = """
window.testVoices = [
  {name: "Local English", lang: "en-IN", localService: true},
  {name: "Local Telugu", lang: "te-IN", localService: true},
  {name: "Local Hindi", lang: "hi-IN", localService: true},
  {name: "Samantha", lang: "en-US", localService: true},
  {name: "Geeta", lang: "te-IN", localService: true},
];
window.SpeechSynthesisUtterance = class {
  constructor(text) { this.text = text; }
};
window.speechSynthesis.getVoices = () => window.testVoices;
window.testReplies = [];
window.speechSynthesis.speak = reply => {
  window.testReplyVoice = [reply.voice?.name, reply.lang];
  window.testReplies.push({text: reply.text, lang: reply.lang});
  reply.onstart();
  setTimeout(reply.onend, 0);
};
"""


def speak(page, text):
    page.wait_for_function("Boolean(window.testBrowserSpeech)")
    page.evaluate("text => window.testBrowserSpeech.deliver(text)", text)


def sarvam_playback(browser):
    """Use real MP3 playback while simulating the optional provider response."""
    page = browser.new_page(service_workers="block")
    sample = page.request.post(BASE + "/api/speech", data={"language": "te", "text": "నమస్కారం"})
    assert sample.ok and sample.headers["x-speech-provider"] == "local"
    page.add_init_script(SPEECH_STUB + REPLY_VOICE_STUB + """
      localStorage.setItem('km-language', 'te');
      window.testAudioStarts = 0;
      const start = AudioBufferSourceNode.prototype.start;
      AudioBufferSourceNode.prototype.start = function (...args) {
        window.testAudioStarts++;
        return start.apply(this, args);
      };
    """)

    def configure(route):
        original = route.fetch()
        config = original.json()
        config["speech"]["sarvam"] = True
        route.fulfill(response=original, json=config)

    requests = []

    def cloud(route):
        requests.append(route.request.post_data_json)
        if len(requests) == 1:
            route.fulfill(status=200, content_type="audio/mpeg", body=sample.body())
        else:
            route.fulfill(status=503, json={"error": "unavailable"})

    page.route("**/api/config", configure)
    page.route(lambda url: url.endswith("/api/speech?provider=sarvam"), cloud)
    page.goto(BASE)
    expect(page.locator("html")).to_have_attribute("lang", "te")
    if page.locator('[data-action="voice-toggle"]').get_attribute("aria-pressed") == "false":
        page.locator('[data-action="quick-ask"]').click()
    page.wait_for_function("window.testAudioStarts === 1")
    assert not page.evaluate("window.testReplyVoice")
    speak(page, "మళ్లీ చెప్పు")
    page.wait_for_function("window.testReplyVoice?.[0] === 'Geeta'")
    page.evaluate("() => { window.speechSynthesis.speak = reply => reply.onerror(); }")
    with page.expect_response(lambda res: res.url.endswith("/api/speech")) as local:
        speak(page, "మళ్లీ చెప్పు")
    assert local.value.ok and local.value.headers["x-speech-provider"] == "local"
    assert len(requests) == 3 and all(item["language"] == "te" for item in requests)
    assert local.value.request.post_data_json == requests[-1]
    page.wait_for_function("window.testAudioStarts === 2")
    page.close()


def run():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"))
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                      color_scheme="light")
        page = context.new_page()
        page.add_init_script(SPEECH_STUB + REPLY_VOICE_STUB)
        page.goto(BASE)
        grid = page.get_by_role("navigation", name="Farm tools")
        expect(grid.get_by_role("button")).to_have_count(10)
        expect(page.locator('[data-action="quick-ask"]')).to_be_visible()
        expect(page.locator(".mic")).to_have_count(0)
        grid.get_by_role("button", name="My Farm", exact=True).click()
        expect(page.locator(".workbench-prompt")).to_contain_text("Which district")
        page.get_by_role("button", name="Home", exact=True).click()
        grid.get_by_role("button", name="Farm weather", exact=True).click()
        expect(page.locator("#farm-weather-title")).to_be_visible()
        page.get_by_role("button", name="Home", exact=True).click()
        page.get_by_role("button", name="Switch to dark theme").click()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        page.get_by_role("button", name="Switch to light theme").click()
        grid.get_by_role("button", name="Crop Doctor", exact=True).click()
        page.wait_for_function("navigator.serviceWorker.controller?.state === 'activated'")
        assert page.request.get(BASE + "/manifest.webmanifest").json()["display"] == "standalone"
        speech = page.request.get(BASE + "/api/config").json()["speech"]
        assert not any(speech[provider] for provider in ("transcribe", "wispr", "sarvam"))
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        speak(page, "My rice leaves have brown spots.")
        expect(page.locator(".assistant-message")).to_contain_text("How many days")
        expect(page.locator("[data-action='replay']")).to_be_visible()
        assert page.evaluate("window.testReplyVoice") == ["Samantha", "en-US"]
        page.get_by_role("button", name="Farm Profile").click()
        page.locator('[data-action="profile-language"][data-code="te"]').click()
        expect(page.locator(".profile-question")).to_contain_text("మిమ్మల్ని ఏ పేరుతో పిలవాలి")
        assert page.evaluate("window.testReplyVoice") == ["Geeta", "te-IN"]
        page.locator('dialog [data-action="close"]').click()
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
        assert "/" in cache_keys and "/assets/farm-card-illustrations.webp" in cache_keys
        assert not any(key.startswith("/api/") for key in cache_keys), cache_keys
        context.set_offline(True)
        page.reload()
        expect(page.locator(".launcher")).to_be_visible()
        context.close()

        page = browser.new_page()
        page.add_init_script("window.SpeechRecognition = undefined; window.webkitSpeechRecognition = undefined;")
        page.goto(BASE)
        page.locator('[data-action="quick-ask"]').click()
        expect(page.get_by_role("alert")).to_contain_text("Microphone speech is unavailable", timeout=10_000)
        hero = page.locator('[data-action="quick-ask"]')
        if hero.count():
            hero.click()
        expect(page.locator("h1")).to_have_text("Ask Mitra")
        expect(page.locator('[data-action="type"]')).to_be_visible()
        sarvam_playback(browser)
        browser.close()
    print("PWA: navigation, microphone, keyless playback, Sarvam fallback, install and offline cache passed.")


if __name__ == "__main__":
    run()
