# Yaad Hai?

**Other apps remind you to call. Yaad Hai? reminds you why.**

When you live away from home, "Call Papa" is easy to ignore. "Ask Papa if he burnt the dosa again" is not. Yaad Hai? ("Remember?") saves small family moments and turns them into reasons to call.

Built for the [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon), **Call Family More** track, Dec 25 to 30, 2026.

**Live app:** https://yaadhai.onrender.com (no login needed)

**Jump to:** [How it works](#how-it-works) · [Set it up](#set-it-up) · [Try it in two minutes](#try-it-in-two-minutes) · [Fix a problem](#fix-a-problem) · [What is built](#what-is-built)

## Try it without a recording

On the home screen, tap **Try a sample call**. You hear an invented call between Meera and her Papa. Sarvam reads it live, usually in under half a minute, and turns it into cards for you to check. Keep them, and Papa's call card shows what to talk about next. Then one button shows Home on the day after Nani's check-up, when she becomes the reason to call. That pretend date only changes what is saved for the sample family. One tap removes the family again.

## How it works

1. **Add a person.** Enter their name and phone number, how often you want to call, and which days suit you.
2. **Say what happened.** After a call, talk for up to 30 seconds in any mix of languages. You can also type a moment, upload a call recording you made, or add a photo or document.
3. **Check the cards.** The app picks out the moments and puts each on a card, in the words that were said. You keep, edit or remove each one, and only the ones you keep are saved.
4. **See when to call, and why.** The home screen shows a reason to call, and the calendar shows check-ups, birthdays and good days to call.
5. **Call, then repeat.** The call card gives you things to talk about. After you tap Call, the app asks "Did you talk?" If you say yes, it plans the next call and offers a new voice note.

For example, you say:

> "Papa ne phir se dosa jala diya and he blamed the pan. Nani ka eye check-up Tuesday ko hai."

You get cards like these:

| Card | About | Type | What it does |
| --- | --- | --- | --- |
| Papa ne phir se dosa jala diya and he blamed the pan. | Papa | 😄 Funny | Gives you a light way to start the next call |
| Nani ka eye check-up Tuesday ko hai. | Nani | 📅 Follow-up | Goes on the calendar, with a call to ask about it the day after |

A photo or document works too. Add a JPG, PNG, PDF or Word file, and say what to look for if you like, such as "only the tablets to buy". Without an instruction, the app picks what is useful:

| You add | You get |
| --- | --- |
| A wedding card | A follow-up for each function, on its date |
| A medicine sheet | One list of medicines to buy, and the next visit if it is written |

There are two more types: 💛 Sweet, and 🤍 Sensitive for illness, money trouble or loss.

*The families in this README are invented.*

### The screens

| Screen | What you do there |
| --- | --- |
| **Home** | Tap the hanging phone for a reason to call. Open a person, call them, or add someone new. |
| **Call card** | See what to talk about: one follow-up, one happy memory and one easy question. Listen to it, call, or tap "Not today". |
| **Person** | Record a note, upload a call, add a photo or document, or type a moment, and see everything saved about them. |
| **Moments** | A diary of every recording, upload and note by date and time, with a short summary for recordings and uploads. Filter it by person or type. Listen to a card, or read it in 10 Indian languages. |
| **Calendar** | See what is coming up and when to call. Add a date yourself. |
| **Ask** (floating button on every screen) | Chat about your saved moments by typing or speaking: "Who should I call today?" Tap the mic once and talk: it sends when you pause. Tell it something new and it makes a card for you to check, or say "Add Nani" and it fills in a form for you to save. |

### From your voice to a card

```mermaid
flowchart TD
    A[Voice note] -->|Saaras v4| T[Text]
    B[Call recording] -->|Saaras v4 Batch| T
    P[Photo or document] -->|Document AI| T
    T -->|Sarvam 105B| D[Draft cards]
    D --> C[Plain code checks the quote, person and date]
    C -->|Sarvam Prism checks for sad moments| R{You review each card}
    R -->|Keep| M[Short summary of the kept cards, which you check]
    M --> S[(Saved in SQLite)]
    R -->|Remove| X[Not saved]
    S --> H[Home, Moments and Calendar]
```

AI handles the language, and ordinary tested code makes the decisions:

- **No invented facts.** Each card needs a quote from what you said. If the quote isn't in the transcript, the card is dropped.
- **Documents.** Each card shows the lines it came from. If a card has a number that is not in those lines, or Prism finds a detail that is not in the document, the card uses the document's own words instead.
- **Dates.** Code turns words like "Tuesday" into a date. If the day or the person is unclear, the app asks you.
- **What to ask.** Sarvam 105B turns each saved moment into a line such as "Ask Papa if the pan is still to blame for the dosa." Prism checks it for made-up details. If it is doubtful, the app shows your own words instead.
- **Next call.** This is your last call plus the gap you chose, moved to a day that suits you. If an event comes first, the call moves to the day after it.
- **Chat answers.** Code works out the dates and today's pick, and Sarvam 105B puts them into words. Sarvam Prism then checks the answer against your saved moments. If it looks made up, the app tries once more, then says it isn't sure. If Prism can't be reached, the answer is shown without this check.
- **Sensitive moments.** The AI's label, a word list and Sarvam Prism each look for them, and any one is enough. They are kept out of the chat and are never used for a playful nudge, and are left out of reasons to call by default.

The rules are in [`rules.py`](backend/app/rules.py), and the card checks are in [`notes.py`](backend/app/notes.py).

### Sarvam products used

| Product | Job |
| --- | --- |
| **Saaras v4**, codemix mode | Turns mixed-language voice notes into text |
| **Saaras v4 Batch API** | Transcribes uploaded calls and separates the two speakers |
| **Document AI** | Reads uploaded photos, PDFs and Word files |
| **Sarvam 105B** | Finds the moments, labels their type, writes the short summaries, and answers in the chat |
| **Bulbul v4 Flash** | Reads cards, the call card and chat answers aloud |
| **Mayura v1** | Translates cards into 10 Indian languages |
| **Dictate** | Turns a spoken chat message into clean text, without the "umm"s |
| **Sarvam Prism** | Catches sad moments, checks chat answers and summaries for made-up details, and tells English from Hinglish |

### Privacy

- The app never records calls. Before you upload a recording, you confirm that everyone on it agreed.
- Audio is deleted right after transcription, even if a later step fails. Transcripts are not kept. Only the cards you keep, the time, and a short summary of those cards are saved.
- An uploaded photo or document is deleted from our server as soon as it is read, and its text is not saved. Sarvam says it [keeps documents for up to 45 days](https://docs.sarvam.ai/doc-ai/resources/data-retention).
- Chats are not saved. Saved phone numbers, and numbers you type in the chat, are never sent to Sarvam.
- Each visitor has a private session and sees only their own family.
- On the live site, names, phone numbers and saved moments are stored in a private [Turso](https://turso.tech) database. If you run the app yourself, they stay in a file on your computer unless you add Turso keys.
- You can delete one moment, one person, or everything you saved.
- Sarvam processes your voice and text. Only the backend calls it, so your API key never reaches the browser.

## Set it up

You need:

- [Python](https://www.python.org/downloads/) 3.12
- [Node.js](https://nodejs.org/) 20 or newer
- [Git](https://git-scm.com/downloads)
- A [Sarvam API key](https://indus.sarvam.ai/key-management), for voice notes, call uploads, listening and translation

Without a key you can still add people, type moments and use the calendar.

### 1. Get the code

```bash
git clone https://github.com/ManasaVysyaraju/YaadHai.git
cd YaadHai
```

### 2. Add your API key

Copy the example settings file:

```bash
copy .env.example .env       # Windows
cp .env.example .env         # macOS or Linux
```

Open `.env` and paste your key:

```text
SARVAM_API_KEY=your_key_here
```

Git ignores `.env`, so your key stays on your computer. You can leave the other two settings as they are:

| Setting | What it does | Default |
| --- | --- | --- |
| `DATABASE_PATH` | Where the data is saved | `backend/yaadhai.db` |
| `COOKIE_SECURE` | Set to `true` when the app is served over HTTPS | `false` |

### 3. Start the backend

**Windows (PowerShell)**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**macOS or Linux**

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/api/health. If you see `{"ok":true}`, the backend is running. The database is created for you.

### 4. Start the frontend

Leave the backend running. Open a **second terminal** in the `YaadHai` folder:

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**.

### Next time

You only need the last command from steps 3 and 4, each in its own folder and terminal. Press `Ctrl+C` to stop either one.

## Try it in two minutes

1. Tap **Add your first person**. Add "Papa" with any made-up number, such as `+91 90000 00001`.
2. Tap **Record a note** and say: *"Papa burnt the dosa again and blamed the pan. He has an eye check-up on Tuesday."*
3. Keep the cards you like and save them.
4. Go to **Home** and tap the hanging phone.
5. Open **Calendar** to see the check-up, and the call to ask about it.

No API key? Use **Or type a moment** in step 2.

## Fix a problem

| Problem | What to do |
| --- | --- |
| "Could not reach the server" or "error 500" on every screen | Check that the backend terminal is still running, then tap Retry. |
| Voice notes, listening or translation fail | Check `SARVAM_API_KEY` in `.env`, then restart the backend. The check below shows which Sarvam call fails. |
| The microphone doesn't work | Allow microphone access, and use `localhost` or HTTPS. Browsers block it on other addresses. |
| The frontend can't find a package | Run `npm install` again in `frontend/`. |
| Your people have disappeared | Data belongs to one browser's private session. Use the same browser, and always open `localhost`, not `127.0.0.1`. |

To test your key with one call each to Bulbul, Saaras and Sarvam 105B, run this from `backend/`. It uses a few credits.

```bash
.venv\Scripts\python.exe scripts/sarvam_check.py    # Windows
.venv/bin/python scripts/sarvam_check.py            # macOS or Linux
```

## Run the tests

From `backend/`. They don't need an API key.

```bash
.venv\Scripts\python.exe -m pytest    # Windows
.venv/bin/python -m pytest            # macOS or Linux
```

## Where things are

```text
backend/
  app/main.py        People, moments, calendar and nudge preview
  app/rules.py       When to call and which moment to use
  app/notes.py       Turns text into checked draft cards
  app/notes_api.py   Voice notes, call uploads and saving approved cards
  app/documents.py   Turns a photo or document into checked draft cards
  app/documents_api.py  Photo and document uploads
  app/voice_api.py   Listen and translate
  app/chat_api.py    The Ask chat
  app/sample_api.py  The sample call and its invented family
  app/calls_api.py   The call card, "Not today" and "Did you talk?"
  app/sarvam.py      Every call to Sarvam
  tests/             Tests for the rules, dates, cards and API
  scripts/           Small scripts that try the real Sarvam APIs
frontend/
  src/screens/       Home, Moments, Calendar, Ask, Person, Add person, Call card
  src/screens/SampleCallScreen.jsx
  src/calling.jsx    Call buttons and "Did you talk?"
  src/capture/       Recorder, call and document upload, and card review
  src/HangingPhone.jsx
```

Built with React and Vite, FastAPI and SQLite (hosted on Turso for the live site).

## What is built

**Working now:** everything described above.

**Coming next**

- Nudges sent on Telegram
- "Your 2026 with Papa", a card of the year's best moments
