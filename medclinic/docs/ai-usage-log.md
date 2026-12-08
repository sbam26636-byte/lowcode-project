# MedClinic — AI Usage Log

## Choosing my CA2 project

I used Club Manager for my earlier coursework. In Week 3, I used Claude to help me define the scope of the project and ChatGPT to support me during development and code review.

After receiving feedback on my project choice, I decided to continue with MedClinic for CA2. It was my own idea, based on a real problem in clinic workflows. Clinic staff need to record tests and let patients know when their results are available.

I kept the scope small. Staff can register a test and mark its result as available. The final step is to notify the patient. The prototype uses fictional data only.

## Week 4 — Reusing the Make automation

I built my first Make scenario by following the instructions from the Week 4 class. When I had difficulty with some of the commands, I asked ChatGPT to explain how to use them and help me finish the setup.

Later, I adapted the automation to send result notifications for MedClinic. I used ChatGPT to help me investigate a notification issue. During a manual test, I sent the `result_available` event from the terminal using `curl`. Make returned `HTTP 200`, the Gmail module ran successfully and I received the demo email.

When I released a result in MedClinic, Flask logged a warning about the notification. I still need to confirm that clicking **Mark as available** triggers a new email.

## Week 5 — Data modelling

I first worked on the Week 5 data model in Club Manager. After choosing MedClinic for CA2, I started applying the same process to the clinic project.

I used ChatGPT to help me understand the SQLite schema. I checked the database and confirmed that a patient can have multiple tests, that the report is stored in the test record and that images are stored in a separate table linked to the test.

I also reviewed the Flask code and confirmed that the application requires a valid patient account before saving a test. SQLite allows `patient_id` to be empty, so Flask currently enforces this rule during test registration.

I still need to document the MedClinic data model with a diagram, decide what should happen if someone tries to delete a patient who has test records, and check which database constraints are covered by tests.

## Original prompts and follow-up questions

### Week 3 — Defining the Club Manager specification

> I want to create Club Membership & Competition Manager web application any club - shooting, running, chess - members, renewals, event, results. week 3: member, event, result, show an event's results. ask me 20 questions 1 at a time to create a specification document that i can give to claude code so it can generate a PoC version.

I asked the AI to interview me one question at a time so I could define the project before generating the prototype.

### MedClinic — Defining the prototype specification

Original prompt excerpt:

> I want to create a web application called MedClinic.

I asked the AI to interview me one question at a time, with 20 questions in total, so I could prepare a specification for Claude Code to generate a proof of concept. I wanted authorised clinic staff to review blood and imaging test results in one place. I specified that reports should contain text, imaging tests should require an image, and incomplete records should remain pending. The prototype would use fictional records and sample images.

### Week 5 — Reviewing the data model

For the MedClinic review, I shared the SQLite schema and the Flask patient validation code. I still need to locate the original modelling prompt from the Club Manager activity.
