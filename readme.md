# Task Reminder Automation Project: KTB

Hi there! 👋

Welcome to another project of mine! This time, I finally decided to fully jump on the AI hype train and start experimenting with it (well it's actually my second AI-related project hehe).

## Background

Juggle a full-time job while running church youth fellowship events? Let's be real: trying to track down every single Person in Charge (PIC) to remind them of their tasks can quickly turn into chaos (not gonna lie, I was drowning in it! 😅).

So, instead of pulling all-nighters chasing people down, I decided to "engineer" my way out of it. Now, I just dump the tasks into a spreadsheet once every two weeks, and boom—the system takes the wheel. Reminders shoot out automatically, and the best part? All the polite, friendly wording is gracefully handled by our dear friend from Google, Gemini! (Seriously, MVP right there. 🙏)

Well then, let's dive into the blueprint!

---

## Tech Stack Used

- **Data Storage & Warehousing:** Google Sheets, BigQuery
- **Core Logic & Processing:** Python, Gemini API
- **Infrastructure & Automation:** Google Cloud Run, Cloud Scheduler, Google Apps Script
- **Email related tasks:** Python `smtplib` (SMTP Library)

---

## Workflow Architecture

```
[Google Sheets] (Task Source: Deadlines, PICs)
       │
       ▼ (Data Ingestion)
[BigQuery]
       │
       ▼ (Queried by Python)
[Python Script] ──(Send raw data)──> [Gemini API]
       │                                  │
       │<────(Human-readable sentences)───┘
       ├──────────────────────────────────┐
       ▼                                  ▼
[SMTP Library]                    [Google Apps Script]
(Send Email to PICs)              (Create Calendar Invites)
       │                                  │
       └─────────────────┬────────────────┘
                         ▼
             [End Users / PICs]
```

---

## Step-by-Step Flow

1. **Task Tracking (Google Sheets):**
   - A centralized Google Sheet is maintained to store all tasks, complete with specific deadlines and assigned PICs.

2. **Data Ingestion (BigQuery):**
   - The Google Sheet data is ingested into BigQuery, serving as a reliable data store ready for direct access.

3. **Natural Language Generation (Python & Gemini):**
   - A Python script queries the data from BigQuery and sends the raw tabular data to the **Gemini API**.
   - Gemini converts the structured table data into polite, personalized, and human-readable reminder sentences tailored to each PIC.

4. **Automated Messaging (SMTP Library):**
   - Python utilizes the built-in `smtplib` library to securely dispatch the Gemini-generated reminder messages directly to each PIC's inbox.

5. **Calendar Integration (Google Apps Script):**
   - A Google Apps Script automatically generates task reminder events in the calendar and sends out official calendar invites to all relevant PICs.

---

## Closing Remarks

Well, that's pretty much it! Thanks a lot for hanging out and reading through the docs. Hope this project inspires you to automate your own chaos and build cool things with AI! 😄🚀
