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
window.SpeechSynthesisUtterance = class {
  constructor(text) { this.text = text; }
};
window.speechSynthesis.getVoices = () => [{name: "Geeta", lang: "te-IN", localService: true}];
window.speechSynthesis.speak = reply => {
  window.testReplyVoice = [reply.voice?.name, reply.lang];
  reply.onstart();
  setTimeout(reply.onend, 0);
};
"""


def sarvam_playback(browser):
    """Use real MP3 playback while simulating the optional provider response."""
    page = browser.new_page(service_workers="block")
    sample = page.request.post(BASE + "/api/speech", data={"language": "te", "text": "నమస్కారం"})
    assert sample.ok and sample.headers["x-speech-provider"] == "local"
    page.add_init_script(REPLY_VOICE_STUB + """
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
    def listen():
        page.locator('[data-action="language"]').click()
        page.locator('[data-action="set-language"][data-code="te"]').click()
    expect(page.locator("html")).to_have_attribute("lang", "te")
    listen()
    page.wait_for_function("window.testAudioStarts === 1")
    assert not page.evaluate("window.testReplyVoice")
    listen()
    page.wait_for_function("window.testReplyVoice?.[0] === 'Geeta'")
    page.evaluate("() => { window.speechSynthesis.speak = reply => reply.onerror(); }")
    with page.expect_response(lambda res: res.url.endswith("/api/speech")) as local:
        listen()
    assert local.value.ok and local.value.headers["x-speech-provider"] == "local"
    assert len(requests) == 3 and all(item["language"] == "te" for item in requests)
    assert local.value.request.post_data_json == requests[-1]
    page.wait_for_function("window.testAudioStarts === 2")
    page.close()


def run():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"))
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page.add_init_script(SPEECH_STUB)
        page.goto(BASE)
        expect(page.get_by_role("navigation", name="Navigation").locator("button")).to_have_count(5)
        expect(page.get_by_role("heading", name="Farm weather")).to_be_visible()
        assert page.evaluate("navigator.serviceWorker.ready.then(registration => registration.active.state)") == "activated"
        assert page.request.get(BASE + "/manifest.webmanifest").json()["display"] == "standalone"
        assert page.request.get(BASE + "/api/config").json()["speech"]["transcribe"] is False
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        mic = page.locator(".mic:visible")
        mic.click()
        expect(mic).to_have_attribute("aria-pressed", "true")
        mic.click()
        expect(page.locator(".assistant-message")).to_contain_text("How many days")
        expect(page.locator("[data-action='replay']")).to_be_visible()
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
        sarvam_playback(browser)
        browser.close()
    print("Default PWA: home, navigation, mock browser microphone, fallback, install manifest and private offline cache passed.")


if __name__ == "__main__":
    run()
