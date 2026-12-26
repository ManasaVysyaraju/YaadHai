# Yaad Hai?

**Other apps remind you to call. Yaad Hai? reminds you why.**

Yaad Hai? ("Remember?") remembers small family moments and turns them into real reasons to call home.

Built for the [Sarvam Year-End Hackathon](https://www.sarvam.ai/year-end-hackathon), **Call Family More** track.

> 🚧 **Being built Dec 25 to 30, 2026.** See [Status](#status) for what works today.

## The problem

When you live away from home, you mean to call your family but keep putting it off, or you don't know what to say. "Call Papa" is easy to ignore.

"Ask Papa if he burnt the dosa again" is not.

## How it works

After a call, you talk for up to 30 seconds, in whatever mix of languages comes naturally:

> "Papa ne phir se dosa jala diya and he blamed the pan. Nani ka eye check-up Tuesday ko hai."

Yaad Hai? turns that into cards like these:

| Card | About | Type | How it helps |
| --- | --- | --- | --- |
| Burnt the dosa again and blamed the pan | Papa | 😄 Funny | A light way to start the next call |
| Has an eye check-up on Tuesday | Nani | 📅 Follow-up | A reason to call the day after |

You keep, edit or remove each card. Only the ones you keep are saved.

*The family in this example is invented.*

## Status

**Working now**

- Add family members, with how often you want to call and which days suit you
- Record a voice note of up to 30 seconds and get moment cards
- Upload a call recording you made, after confirming everyone on it agreed
- Type a moment yourself
- Review every card before it is saved; the app asks when a person or date is unclear
- See the next nudge date for each person
- Tap the hanging phone on the home screen for a reason to call, taken from your saved moments
- See every moment in one place, by person or type
- See check-ups, birthdays and good days to call on a calendar, and add a date
- Listen to a saved card, or see it in 10 Indian languages: Hindi, Bengali, Gujarati, Kannada, Malayalam, Marathi, Odia, Punjabi, Tamil and Telugu

**Coming next**

- The nudge message, sent on Telegram
- A call card with one follow-up, one happy memory, one easy question and a Call button, which you can also hear
- "Did you talk?" after each call
- "Your 2026 with Papa", a card of the year's best moments

## Sarvam products used

| Product | What it does here | Where |
| --- | --- | --- |
| **Saaras v4**, codemix mode | Turns mixed-language voice notes into text | [`sarvam.py`](backend/app/sarvam.py) |
| **Saaras v4 Batch API**, two speakers | Transcribes uploaded call recordings and separates the speakers | [`sarvam.py`](backend/app/sarvam.py) |
| **Sarvam 105B** | Finds the moments, words the cards and labels their type | [`notes.py`](backend/app/notes.py) |
| **Bulbul v4 Flash** | Reads saved cards aloud | [`voice_api.py`](backend/app/voice_api.py) |
| **Mayura v1** | Shows saved cards in everyday Hindi, Tamil and eight other Indian languages | [`voice_api.py`](backend/app/voice_api.py) |

## AI for language, plain code for decisions

Sarvam's models understand what you said. Ordinary, tested code does the rest:

- **No invented facts.** Each card must come with a quote from what you said. If the quote isn't in the transcript, the card is dropped.
- **Dates.** Code turns words like "Tuesday" into a date, or asks you.
- **When to nudge.** The next nudge is your last call plus the gap you chose, moved to a day that suits you. A dated follow-up comes up the day after the event.
- **No nagging.** The rules allow at most one nudge a day across the whole family.
- **Care with hard news.** Illness, money trouble, fights and deaths are marked sensitive. They are never used for a playful nudge and are left out of nudges by default.

The rules are in [`rules.py`](backend/app/rules.py).

## Privacy

- The app never records calls.
- It deletes audio right after transcription, even if a later step fails.
- It never saves transcripts, translations or the audio of cards read aloud.
- It saves nothing until you approve it.
- Each visitor has a private session and sees only their own family.
- Sarvam processes your voice and text. Its API is called only from the backend, so the key never reaches the browser.

## Run it yourself

You need Python 3.12, Node.js and a [Sarvam API key](https://indus.sarvam.ai/key-management).

**1. Get the code**

```bash
git clone https://github.com/ManasaVysyaraju/YaadHai.git
cd YaadHai
```

Copy `.env.example` to `.env` and add your key:

```text
SARVAM_API_KEY=your_key_here
```

**2. Start the backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS or Linux
pip install -r requirements.txt
uvicorn app.main:app --reload
```

**3. Start the frontend**, in a second terminal

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Browsers allow the microphone only on `localhost` or over HTTPS.

**Run the tests** from `backend/`, with the virtual environment active. They don't need an API key.

```bash
pytest
```

## Built with

React and Vite, FastAPI, SQLite, and Sarvam APIs for all the AI.
