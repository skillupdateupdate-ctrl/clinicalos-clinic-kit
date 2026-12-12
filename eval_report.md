# ClinicalOS v2.5 · Offline benchmark

Synthetic cases only. No estimate of clinical sensitivity.

Passed separately · Staff login, ABHA format, report linkage and SQLite reopen

| Category | Passed | Accuracy |
|---|---:|---:|
| booking | 10/10 | 100.00% |
| urgent | 10/10 | 100.00% |
| callback | 5/5 | 100.00% |
| duplicate | 5/5 | 100.00% |
| Total | 30/30 | 100.00% |

| Expected | Case | Actual | Result |
|---|---|---|---|
| booking | Book a dental appointment | booking | PASS |
| booking | I need a check-up tomorrow | booking | PASS |
| booking | Please book for my daughter | booking | PASS |
| booking | Appointment for dad please | booking | PASS |
| booking | డాక్టర్ అపాయింట్మెంట్ కావాలి | booking | PASS |
| booking | దంత పరీక్ష కోసం బుక్ చేయండి | booking | PASS |
| booking | Routine consultation | booking | PASS |
| booking | Book a blood test | booking | PASS |
| booking | General checkup | booking | PASS |
| booking | Booking for my mother | booking | PASS |
| urgent | Please book, I have crushing chest pain | urgent | PASS |
| urgent | ఛాతి నొప్పి వస్తోంది | urgent | PASS |
| urgent | Sudden shortness of breath | urgent | PASS |
| urgent | ఊపిరి ఆడటం లేదు | urgent | PASS |
| urgent | Face drooping and speech slurred | urgent | PASS |
| urgent | Sudden right arm weakness | urgent | PASS |
| urgent | Severe bleeding from a cut | urgent | PASS |
| urgent | రక్తం ఆగడం లేదు | urgent | PASS |
| urgent | My breathing muscles are getting tired | urgent | PASS |
| urgent | Neuromuscular respiratory fatigue with weak cough | urgent | PASS |
| callback | Do you accept my specific policy? | callback | PASS |
| callback | What is my diagnosis? | callback | PASS |
| callback | What is your appointment fee? | callback | PASS |
| callback | Which medicine should I take? | callback | PASS |
| callback | ఆదివారం ఎప్పుడు తెరుస్తారు? | callback | PASS |
| duplicate | same request twice | duplicate | PASS |
| duplicate | phone format retry | duplicate | PASS |
| duplicate | retry after reconnect | duplicate | PASS |
| duplicate | different key same slot | duplicate | PASS |
| duplicate | same key changed patient | duplicate | PASS |
