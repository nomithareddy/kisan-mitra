# Kisan Mitra judge demo

## Rehearsal checklist

1. From the repository root, start the keyless local speech build and open [Kisan Mitra](http://localhost:3000/).

   ```sh
   docker compose -f docker-compose.yml -f compose.speech.yml up --build
   ```

   The first local speech build downloads its model files. If the app is already running on port 3000, use that instance or stop your earlier Compose project before starting another on the same port.

2. In desktop Chrome, allow microphone and camera access for localhost. Load [application capabilities](http://localhost:3000/api/config). For this rehearsal, check that `speech.transcribe`, `speech.synthesize`, and `speech.video` are `true`. Use trusted HTTPS for a phone or Android APK.
3. Open a fresh Chrome profile or private window for the walkthrough. Populate a sample Farm Profile with a two-acre farm, rice, a half-acre mango block, and coconut trees along the boundaries. Choose the language you'll speak in.
4. In **My Farm**, say “I farm in Guntur and have canal water.” Confirm the calendar has 12 months. In **Money & Records**, say “I sold rice for 8500 rupees,” verify the readback, and say “save.” That is the only starting transaction for the walkthrough.
5. Keep one clear crop photo and one short MP4 ready. In Crop Doctor, use **Show your crop** for the photo or **Add a crop video** for video. Check that the attachment appears and the reply describes visible evidence cautiously. Use a video up to 30 seconds and 20 MB. Photos are capped at 8 MB.
6. Reopen the home screen and listen for the greeting in the saved language. Tap **Ask Mitra** once if the browser asks for a gesture, then approve microphone access if prompted. Wait for the listening indicator before speaking. The microphone reopens after each reply. If a word is missed, repeat the relevant crop, symptom, or amount. Use the top-bar voice control to pause when needed.

## Mentor round · four minutes

Use the running app and the sample profile above. The event gives you two to three minutes to demonstrate the core task and your strongest feature, then time for questions. [Finale rules](https://claude.ai/artifact/8BXEucbGVhE4uBtXLYVBbo)

| Time | Action |
| --- | --- |
| 0:00–0:20 | Open the home screen and let the app greet the farmer in Telugu. Explain why the farmer uses voice while working. |
| 0:20–1:25 | Say “పంట వైద్యుడు తెరవండి” or tap **Crop Doctor**. Ask about rice leaves and answer the spoken follow-up. Show a photo or short video and let the app read its guidance. |
| 1:25–2:30 | Open **Money & Records**. Speak the rice wage below, listen to the readback, confirm it and ask for the balance. With the sample sale and this wage, the balance should be ₹7,300. |
| 2:30–2:45 | Open **My Farm**. Show this month's work and the source under a harvest window. |
| 2:45–4:00 | Take questions. Offer to let the mentor change the crop, water source or wage amount. |

Open with “Kisan Mitra helps smallholder farmers in India talk through a crop problem in their own language. I’ll show you a Telugu conversation and how that farmer records a wage without typing.”

## Jury round · six minutes including Q&A

Run the PowerPoint and open the app in another window before the slot. The proposed timing gives the jury two minutes for questions. The event calls for an on-stage live demo. [Finale rules](https://claude.ai/artifact/8BXEucbGVhE4uBtXLYVBbo)

| Time | Action |
| --- | --- |
| 0:00–0:35 | Use slides 1–2. Name the first users and the cost of a missed or delayed task. Describe the market figure as a historical count of farm holdings. Attribute the Nellore interview evidence separately from the proposed Kisan Mitra pilot. |
| 0:35–2:55 | Switch from slide 3 to the app. Complete Crop Doctor live in Telugu. Show a crop attachment, ask My Farm when mango harvest starts, then log and confirm the sample rice wage. |
| 2:55–3:35 | Use slides 4–6. Explain how the saved profile, district references and confirmation keep the tasks connected. Say which speech and model paths the running instance uses. |
| 3:35–4:00 | Use slides 7–8. Name the risks around recognition, uncertain advice and pilot consent. Share the proposed recruitment goal and the two-week return-use target. |
| 4:00–6:00 | Take questions. Keep slide 9 and the clickable architecture available for a deeper follow-up. |

Close with “We’re starting with Telugu-speaking farmers on their own phones. We’ll measure whether they can finish by voice and whether they come back to use it after two weeks.”

If speech stalls, repeat the crop, symptom, or amount once after the listening indicator. Then use **Tap to speak** for a single turn. If permissions prevent recording, explain the issue and demonstrate the separate typed recovery path. Keep the Compose instance available for the on-stage demo when a hosted service is unavailable.

For an optional recording, follow the mentor run and stop before questions. The earlier prototype brief limited the YouTube clip to three minutes.

## Spoken prompts

| Language | First spoken question | Follow-up reply |
| --- | --- | --- |
| English | My rice leaves have brown spots. | It started three days ago. |
| Telugu | నా పొలంలో వరి పంట ఉంది. ఆకుల మీద నల్ల మచ్చలు కనిపిస్తున్నాయి. | మూడు రోజులుగా ఈ సమస్య ఉంది. |
| Hindi | मेरे खेत में धान की फसल है। पत्तियों पर काले धब्बे हैं। | यह समस्या तीन दिन पहले शुरू हुई। |

| Moment | Telugu prompt |
| --- | --- |
| Choose the language | తెలుగు |
| Name the farm and water source | గుంటూరులో వరి, మామిడి పండిస్తున్నాను. నాకు కాలువ నీరు ఉంది. |
| Ask about harvest | మామిడి కోత ఎప్పుడు? |
| Record the demonstration wage | వరికి పన్నెండు వందల రూపాయలు కూలి ఇచ్చాను. |
| Confirm the readback | సేవ్ చేయండి. |
| Ask about rice records | వరి అమ్మకాల నుంచి ఎంత వచ్చింది? |
| Pause active listening | వాయిస్ ఆపండి. |

## Off-script judge checks

- Say “I depend on rain alone” in My Farm. The calendar should omit rice windows that require assured irrigation and explain the omission.
- Enter “I paid ₹500 each to two workers.” Money & Records should ask for the total. Correct a draft amount, cancel one, and reload to verify only confirmed entries remain.
- Pause during a response or navigate home while listening. Confirm that the app stops reopening the microphone. Try a different supported language in Farm Profile.
- Try Crop Doctor with a leaf that is hard to see. The app should describe the limits of the available evidence and ask for context.

## Answers for Q&A

- **What did you build yourselves?** “We built the voice turn controller, the farm profile and conversation memory, the local crop lookup, the district calendar rules, and the ledger's readback and confirmation. Whisper handles recognition and we can use an optional model to add context to crop guidance.”
- **What works when a provider fails?** “This demo runs with local Whisper, crop references and rules without paid keys. Crop questions, calendar rules and confirmed records work while our backend is up. The app shows a fallback when a live forecast or price is unavailable.”
- **Why will farmers use it?** “They can ask while holding a crop or doing other work. A Nellore study found demand for mobile crop advice. Our proposed farmer-group pilot will measure whether people finish by voice, save time and come back on their own phones.”
- **What is still open?** “We tested synthetic recordings through real recognition and tested the APK's launch in an emulator. Now we need field-noise tests, physical Android devices and extension review of the guidance. The pilot will ask consent before collecting any recordings.”

## Check the finale submission

1. Clone the public repository into a new directory and run `docker compose up --build` without a `.env`. With another app already using port 3000, set `APP_PORT=3351 API_PORT=8351` for the smoke test. The project default remains port 3000.
2. Open the app and check `/api/health`, `/api/farm-plan`, and `/api/farm-records`. The finale source returns HTTP 200 from all three. If the planner or records route returns 404, check the branch or deployed commit.
3. Open the [finale PowerPoint](../submission/kisan-mitra-finale-pitch.pptx) on the presentation laptop, and rehearse switching to the running app. Keep the [PDF copy](../submission/kisan-mitra-finale-pitch.pdf) for reading and sharing.
4. Submit the verified GitHub link and PowerPoint through the event Google Form between 1:30 and 2:30 p.m. India time on 13 December. Include a hosted link only if it serves the same finale build. [Finale rules](https://claude.ai/artifact/8BXEucbGVhE4uBtXLYVBbo)

## Audience and pilot

The initial users are small and marginal farmers who would rather speak about a crop or transaction than fill out a form. Start with Telugu-speaking farmer groups in the three calendar districts. The 2015–16 Agriculture Census counted roughly 126 million small and marginal operational holdings nationally, 86.08% of holdings in that census. The district pilot is a small part of that historical opportunity. [All India Agriculture Census report](https://hortharyana.gov.in/images/docs/statisticalData/AgriCensus2015-16.pdf#page=51)

A 2019 Nellore study interviewed 120 farmers visiting a local extension centre. About 73% wanted mobile advice on identifying and managing crop disease. This informs the choice of workflow. Measure Kisan Mitra's own time savings and use in the proposed pilot. [Nellore study](https://www.ijcmas.com/abstractview.php?ID=13864&SNo=362&vol=8-7-2019)

ICAR's Kisan Sarathi already offers local-language advice and voice features. The proposed reason to switch is that Crop Doctor, the farm calendar, and a voice-confirmed ledger share the farmer's profile. Local extension review and farmer producer organisation distribution are the planned sources of trust, with partner interest still to be confirmed. [ICAR annual report](https://icar.gov.in/sites/default/files/2026-11/ICAR%20Annual%20Report%202025-26%20English.pdf#page=128)

Recruit a first group through a local farmer producer organisation and review the crop guidance with a Krishi Vigyan Kendra. Track tasks completed without typing, corrected amounts before saving, and return visits over a crop season. Regional accent and field-noise performance still need pilot measurement. Keep spray decisions with local experts and calendar dates at the level of planning windows.

More questions are available in the [ten-scenario demo pack](../knowledge/scenarios.json). The [published prototype](https://kisan-mitra-928c.onrender.com) is the default server for the downloadable APK. Connect the APK to a finale build over trusted HTTPS with its **Server** button.
