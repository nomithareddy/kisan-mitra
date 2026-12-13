"""Run the two workbench flows with controlled browser recognition and the real API."""
import os

from playwright.sync_api import expect, sync_playwright

from pwa_smoke import BASE, REPLY_VOICE_STUB

MIC = """
window.webkitSpeechRecognition = undefined;
window.testVoices.push({name: "Local Hindi", lang: "hi-IN", localService: true});
window.sentToMic = [];
window.SpeechRecognition = class {
  start() {
    window.farmTestMic = this;
    this.onstart();
  }
  deliver(transcript) {
    window.farmTestMic = null;
    window.sentToMic.push([transcript, this.lang]);
    const result = [{transcript}];
    result.isFinal = true;
    this.onresult({resultIndex: 0, results: [result]});
    this.onend();
  }
  stop() { this.abort(); }
  abort() {
    if (window.farmTestMic === this) window.farmTestMic = null;
    this.onend?.();
  }
};
"""


def speak(page, text):
    page.wait_for_function("Boolean(window.farmTestMic)")
    page.evaluate("(text) => window.farmTestMic.deliver(text)", text)


def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("CHROME_CHANNEL", "chrome"))
        context = browser.new_context(viewport={"width": 320, "height": 760}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.add_init_script(REPLY_VOICE_STUB + MIC)
        page.goto(BASE)
        page.locator('[data-view="farm"]').click()
        expect(page.locator(".workbench-prompt")).to_contain_text("Which district")
        page.locator('[data-action="handsfree"]:visible').click()
        speak(page, "I grow rice and mango in Guntur")
        expect(page.locator(".workbench-prompt")).to_contain_text("depend on rain")
        speak(page, "I have canal water")
        expect(page.locator(".farm-calendar")).to_be_visible()
        expect(page.locator(".month-button")).to_have_count(12)
        speak(page, "When is the mango harvest?")
        expect(page.locator(".workbench-prompt")).to_contain_text("April, May")
        speak(page, "stop listening")
        expect(page.locator('[data-action="handsfree"]:visible')).to_have_attribute("aria-pressed", "false")
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        page.locator('.crop-chip[data-crop="rice"]').click()
        expect(page.locator(".farm-ledger h2")).to_have_text("Rice")
        page.locator('[data-action="handsfree"]:visible').click()
        speak(page, "I paid twelve hundred rupees in wages for rice")
        expect(page.locator(".record-review")).to_contain_text("₹1,200")
        assert page.request.get(BASE + "/api/farm-records").json()["totals"]["count"] == 0
        speak(page, "Actually change the total to 1000 rupees")
        expect(page.locator(".record-review")).to_contain_text("₹1,000")
        speak(page, "Save it")
        expect(page.locator('[data-total="costs"]')).to_contain_text("₹1,000")
        speak(page, "I sold rice for 8500 rupees")
        expect(page.locator(".record-review")).to_contain_text("₹8,500")
        speak(page, "Yes save")
        expect(page.locator('[data-total="net"]')).to_contain_text("₹7,500")
        speak(page, "How much did I earn from rice?")
        expect(page.locator(".workbench-prompt")).to_contain_text("7500 rupees")
        speak(page, "stop listening")
        expect(page.locator('[data-action="handsfree"]:visible')).to_have_attribute("aria-pressed", "false")
        page.reload()
        page.locator('[data-view="records"]').click()
        expect(page.locator('[data-total="net"]')).to_contain_text("₹7,500")
        assert page.request.get(BASE + "/api/farm-records").json()["totals"]["count"] == 2
        assert not page_errors, page_errors
        context.close()

        localized = (
            ("te", "వరంగల్‌లో వరికి కాలువ నీరు ఉంది", "వరికి పన్నెండు వందల రూపాయలు కూలి ఇచ్చాను",
             "వరంగల్", "్ సేవ చేయం డి", "భద్రపరిచాను"),
            ("hi", "गुंटूर में नहर से धान उगाता हूँ", "धान के लिए बारह सौ रुपये मज़दूरी दी",
             "गुंटूर", "दर्ज करें", "दर्ज हो गया"),
        )
        for language, setup, wage, district, confirm, saved in localized:
            isolated = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
            local = isolated.new_page()
            local.add_init_script(REPLY_VOICE_STUB + MIC)
            local.add_init_script(f"localStorage.setItem('km-language', '{language}')")
            local.goto(BASE)
            local.locator('[data-view="farm"]').click()
            local.locator('[data-action="handsfree"]:visible').click()
            speak(local, setup)
            expect(local.locator(".farm-calendar h2")).to_contain_text(district)
            assert local.evaluate("window.testReplyVoice[1]") == language + "-IN"
            local.locator('.topbar [data-action="home"]').click()
            local.locator('[data-view="records"]').click()
            local.locator('[data-action="handsfree"]:visible').click()
            speak(local, wage)
            expect(local.locator(".record-review")).to_contain_text("₹1,200")
            speak(local, confirm)
            expect(local.locator(".workbench-prompt")).to_contain_text(saved)
            assert local.evaluate("window.sentToMic.every(([text, locale]) => locale.startsWith(document.documentElement.lang))")
            assert local.request.get(BASE + "/api/farm-records").json()["totals"]["costs"] == 120000
            isolated.close()
        browser.close()
    print("English, Telugu and Hindi farm planning, voice readback, confirmed ledger and persistence passed.")


if __name__ == "__main__":
    run()
