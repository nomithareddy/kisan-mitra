"""Drive the spoken profile interview through the real application API."""
import os

from playwright.sync_api import expect, sync_playwright

from pwa_smoke import BASE, REPLY_VOICE_STUB

PROFILE_SPEECH = """
window.profileInputs = [
  ["Telugu or Hindi", "Telugu"], "Tell you", ["The logo", "The Lugu."],
  "నా పేరు రవి", "రెండు హెక్టార్లు", "ना दग्गर 2 एकराल पोलं ఉంది", "ఉత్తర పొలం",
  "أرَ ఎకరన్లో మామిడి చెట్లు ఉన్నాయి", "పులం గట్ల మీద కొర్బరి చెట్లు ఉన్నాయ్",
];
window.profileLocales = [];
window.profileAlternativeCounts = [];
window.profilePlayback = [];
const previewSpeak = window.speechSynthesis.speak;
window.speechSynthesis.speak = reply => {
  window.profilePlayback.push({text: reply.text, lang: reply.lang});
  previewSpeak(reply);
};
window.SpeechRecognition = class {
  start() {
    window.profileLocales.push(this.lang);
    window.profileAlternativeCounts.push(this.maxAlternatives || 1);
    window.currentProfileMic = this;
    this.onstart();
    if (window.profileInputs.length && document.querySelector('dialog[open] .profile-question')) setTimeout(() => {
      if (window.currentProfileMic === this) this.deliver(window.profileInputs.shift());
    }, 35);
  }
  deliver(options) {
    window.currentProfileMic = null;
    const result = [options].flat().slice(0, this.maxAlternatives || 1).map(transcript => ({transcript}));
    result.isFinal = true;
    this.onresult({resultIndex: 0, results: [result]});
    this.onend();
  }
  stop() { this.abort(); }
  abort() {
    if (window.currentProfileMic === this) window.currentProfileMic = null;
    this.onend?.();
  }
};
"""


def run():
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"),
                                         args=["--autoplay-policy=document-user-activation-required"])
        context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.add_init_script(REPLY_VOICE_STUB + PROFILE_SPEECH)
        page.goto(BASE)
        page.locator('[data-action="profile"]').click()
        expect(page.locator("html")).to_have_attribute("lang", "te")
        summary = page.locator(".profile-summary")
        expect(summary).to_contain_text("అర ఎకరంలో మామిడి చెట్లు")
        expect(summary).to_contain_text("కొబ్బరి చెట్లు")
        assert page.request.get(BASE + "/api/farm-profile").json()["profile"] is None
        page.wait_for_function("Boolean(window.currentProfileMic)")
        assert page.evaluate("window.profileLocales") == [*["en-IN"] * 3, *["te-IN"] * 7]
        assert page.evaluate("window.profileAlternativeCounts") == [4, 4, 4, *[1] * 7]
        playback = page.evaluate("window.profilePlayback")
        assert all("I missed the language" in item["text"] for item in playback[1:3])
        assert all(item["lang"] == "te-IN" for item in playback[3:])
        page.evaluate("window.currentProfileMic.deliver('అబును సేవ చేయండి.')")
        expect(page.locator(".profile-notice")).to_contain_text("భద్రపరిచాను")
        saved = page.request.get(BASE + "/api/farm-profile").json()["profile"]
        assert saved["language"] == "te" and saved["name"] == "రవి" and saved["acres"] == 2
        assert saved["plantings"][0]["acres"] == .5
        assert saved["boundaries"][0]["crop"] == "coconut" and saved["boundaries"][0]["acres"] is None

        page.reload()
        page.locator('[data-action="profile"]').click()
        expect(page.locator(".profile-question")).to_contain_text("నమస్కారం రవి గారూ")
        expect(summary).to_contain_text("ఉత్తర పొలం")
        page.evaluate("window.profileInputs = ['మూడు ఎకరాలు', 'సేవ్ చేయండి']")
        summary.locator('[data-field="acres"]').click()
        expect(page.locator(".profile-notice")).to_contain_text("భద్రపరిచాను")
        edited = page.request.get(BASE + "/api/farm-profile").json()
        assert edited["revision"] == 2 and edited["profile"]["acres"] == 3
        assert edited["profile"]["plantings"] == saved["plantings"]
        page.locator('dialog [data-action="close"]').click()
        page.locator('[data-view="doctor"]').click()
        expect(page.locator("h1")).to_contain_text("పంట వైద్యుడు")
        page.wait_for_function("Boolean(window.currentProfileMic)")
        page.evaluate("window.currentProfileMic.deliver('ఆకుల మీద మచ్చలు ఉన్నాయి')")
        reply = page.locator(".assistant-message").last
        expect(reply).to_contain_text("మామిడి")
        expect(reply).to_contain_text("కొబ్బరి")
        assert not errors, errors
        context.close()
        browser.close()
    print("Telugu profile voice flow, confirmation, persistence, and Crop Doctor context passed.")


if __name__ == "__main__":
    run()
