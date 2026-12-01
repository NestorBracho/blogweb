In 2026 I designed and built, almost entirely on my own, a mobile app for the World Bank Group. It lets village committees check on site the state of their community's infrastructure: a well, a school, a latrine. Every visit carries its answers, its coordinates and a photo as evidence.

One requirement changed everything: it had to work with no connection. Nobody knows whether a piece of infrastructure works better than the community that uses it, and those communities are often where coverage fails. An app that depends on the network is no use there.

The project stopped before the pilot, but the design decisions are the same for any app that has to work without a network.

At first it looked like one more requirement. It wasn't. It touches almost everything, above all things nobody thinks about in a normal app because the network is just there. This post covers what they were.

## Saving is not sending

In a connected app, tapping "Send" sends. Here, tapping "Send" saves the report on the phone and puts it in an outbox. The real sending happens later, when there is a network, and it can take hours or days.

That means every report needs a visible status: queued, sending, sent or failed. If the person who made the visit can't tell what has arrived and what hasn't, they stop trusting the app, or they do the visit twice.

## Having wifi is not having internet

The easy option is to send when the phone says it is connected. But being connected to a network doesn't mean there is internet: a captive portal, a router with no way out or a server that is down all give the same signal, and every failed attempt would use up a retry.

So the app checks twice. A cheap check, the system's, to know whether it is worth trying. And a real one before emptying the outbox: a small request to the server. If it doesn't answer, nothing is sent and no retry is used up.

## Retry, but not always

When a send fails, you have to decide whether it is worth repeating. A network failure or a server error, yes: it is retried with growing waits, from 30 seconds up to 15 minutes at most. A report the server rejects because it is wrong, no: repeating it won't fix it, so it is marked as failed and shown.

Sending starts on its own: when the app opens, when the connection comes back, when the app returns to the foreground and right after a visit is finished. And there are never two at once.

## The same report, twice

With poor coverage this happens: the phone sends the report, the server stores it, and the response gets lost on the way back. As far as the phone knows, the send failed. It retries, and the server receives the same report a second time.

The fix is for every report to be born with its own identifier on the phone, before it is sent. The server uses it to recognise what it already has and answer "already got it" instead of creating a duplicate.

## The session can't depend on the network

Normally, opening an app checks the session with the server. With no network that check fails, and a normal app would send you back to the login screen. Here that would mean not being able to work all day.

The session is restored from the phone instantly and checked with the server in the background when possible. A network failure doesn't end the session. Only the server ends it, when it explicitly says it is no longer valid.

## The form has to be on the phone too

Surveys are defined on the server and can change. To fill them in and validate them with no network, the app keeps on the phone the definition of every form and its English and French translations. Answers are stored with their original value, not the translated text, so the phone's language never changes the data that arrives.

If the app closes in the middle of a visit, because the battery runs out or the system kills it, the draft has been saving itself and the visit picks up where it was.

## Updating an app that has data inside

On a server, a database migration runs once and that's it. In a mobile app, every phone has its own database, can skip versions and can hold reports that haven't been sent. You can't wipe it and start over.

Every time it starts, the app checks what its database is missing and adds it, without touching what is already there.

## What comes from the server can't overwrite what hasn't gone out yet

The app also downloads assigned tasks from the server. If a task is marked as done on the phone but that change hasn't been sent yet, the download can't put it back to pending. Local changes waiting to be sent win.

## Privacy with no network

Some forms allow anonymous reports. Anonymity is applied on the phone, before anything is stored: the location is rounded to just over a kilometre, the time is cut to the hour and the device identifier is removed. That way not even the local copy keeps the precise data.

## How it is built

Screens never talk to the server. They always read from the phone, and a sync service takes care of sending what is pending and fetching what is new. In between there are repositories with a shared interface, so local storage and the API are interchangeable pieces.

I built it with [Claude Code](https://code.claude.com/docs/en/overview), one user story at a time, with tests for each: the app has more than 280 automated tests.

Stack: React Native, Expo, TypeScript, SQLite, Zustand, react-hook-form, zod, Mapbox and i18next.

## If you are in the same situation

If your app has to work where the network doesn't reach, think about "offline" from day one, not as a feature added at the end. Almost everything in this post would be much more expensive to change later.

The full case is on [Offline-first mobile app for participatory monitoring](/en/cases/participatory-monitoring-app/). If you have a product like this on your hands, [let's talk](/en/contact/).
