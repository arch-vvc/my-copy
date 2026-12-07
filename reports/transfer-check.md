# Does the vaccine trial predict real performance?

## SCMS: PASS

Kendall tau between trial score and real next month lift over 18 detector settings: 0.52, bootstrap 95% interval [0.26, 0.75]. Pass needs the interval above 0.

### Documented events

| Event | Expected | Got |
|---|---|---|
| Haiti earthquake | caught | caught |
| Cote d'Ivoire crisis | caught | caught |
| South Africa strikes | caught | caught |
| Eyjafjallajokull ash cloud | missed | missed |

By chance, a random large country over a random 9 months counts as caught 52% of the time, so these three hits are weak evidence.

## DataCo: PASS

Kendall tau between trial score and real next month lift over 18 detector settings: 0.39, bootstrap 95% interval [0.01, 0.68]. Pass needs the interval above 0.

Caveats: the settings are not independent, so the bootstrap interval is optimistic. The event
windows come from the old pipeline's documented list. With four events this is an illustration.
