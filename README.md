# FIFA Fantasy Predictor

## Process
### Match Data
Analysis of betting odds, including expected goals and clean sheet percentage was collected for each match. For example, Germany is expected to score 3.98 goals against Curacao in their first match

### Player Data
A collection of player data was processed, see `dataset`. Different metrics, including national goals, club goals/assists and foul data was collected. They were then turned into metrics, including percentage of matches where a red card was given. Club and national goals and club assist metrics were averaged within teams to get the share of goals scored by a given player.

### Expected Points
Given that A. Germany should get 3.98 goals in their first match, 
    B. Deniz Undav scores approx. 15% of German goals
    and C. A goal is worth 5 points for a striker in FF
We can approximate that Mr. Undav will gain ≈ 3 points through goal scoring.

The same points calculations are done for all metrics that we have. This gives Neymar the most points out of all players for the group stages, 24.85 points.

After this, I used PuLP to create a linear optimiser, with the rules as constraints. This gave me a team for MD1 (Matchday 1), along with two pairs of substitutions for MD2 and 3



## Results
I don't think this is too good. It definitely selects good players, but players that play in both small club and small country leagues are boosted too much. The +2 rule scouting bonus rule included in the expected score predictions makes this worse.
The budget left 6.3 million to spare, although it was still able to include players with a better predicted score


## Rules
You get 100 million to choose 15 players, who earn points based on how they perform


| Action | Goalkeepers | Defenders | Midfielders | Forwards |
|---|---:|---:|---:|---:|
| Goal scored | +9 | +7 | +6 | +5 |
| Clean Sheet (60+ mins) | +5 | +5 | +1 | — |
| Assist | +3 | +3 | +3 | +3 |
| Penalty save | +3 | — | — | — |
| Winning a penalty | +2 | +2 | +2 | +2 |
| Every 3 saves | +1 | — | — | — |
| Every 3 tackles | — | — | +1 | — |
| Every 2 chances created | — | — | +1 | — |
| Every 2 shots on target | — | — | — | +1 |
| Appearance (up to 60 mins) | +1 | +1 | +1 | +1 |
| Appearance (60+ mins) | +1 | +1 | +1 | +1 |
| First goal conceded | 0 | 0 | — | — |
| Yellow Card | -1 | -1 | -1 | -1 |
| Conceding a penalty | -1 | -1 | -1 | -1 |
| Each additional goal conceded | -1 | -1 | — | — |
| Red Card | -2 | -2 | -2 | -2 |
| Own Goal | -2 | -2 | -2 | -2 |

### Bonus Points

| Action | Points |
|---|---:|
| Goal from direct free-kick | +1 |
| Scouting bonus (<5% ownership & 4+ pts) | +2 |


