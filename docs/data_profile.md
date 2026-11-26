# IPL dataset profile

Generated from the local CSV files by `python -m scripts.profile_data`. All counts and ranges below are computed from those files.

## Matches

Rows: **1,095**  
Columns: **20**

### Columns and dtypes

| Column | CSV dtype | Nulls |
|---|---:|---:|
| `id` | `int64` | 0 |
| `season` | `object` | 0 |
| `city` | `object` | 51 |
| `date` | `object` | 0 |
| `match_type` | `object` | 0 |
| `player_of_match` | `object` | 5 |
| `venue` | `object` | 0 |
| `team1` | `object` | 0 |
| `team2` | `object` | 0 |
| `toss_winner` | `object` | 0 |
| `toss_decision` | `object` | 0 |
| `winner` | `object` | 5 |
| `result` | `object` | 0 |
| `result_margin` | `float64` | 19 |
| `target_runs` | `float64` | 3 |
| `target_overs` | `float64` | 3 |
| `super_over` | `object` | 0 |
| `method` | `object` | 1,074 |
| `umpire1` | `object` | 0 |
| `umpire2` | `object` | 0 |

### CSV column names

`id`, `season`, `city`, `date`, `match_type`, `player_of_match`, `venue`, `team1`, `team2`, `toss_winner`, `toss_decision`, `winner`, `result`, `result_margin`, `target_runs`, `target_overs`, `super_over`, `method`, `umpire1`, `umpire2`

## Deliveries

Rows: **260,920**  
Columns: **17**

### Columns and dtypes

| Column | CSV dtype | Nulls |
|---|---:|---:|
| `match_id` | `int64` | 0 |
| `inning` | `int64` | 0 |
| `batting_team` | `object` | 0 |
| `bowling_team` | `object` | 0 |
| `over` | `int64` | 0 |
| `ball` | `int64` | 0 |
| `batter` | `object` | 0 |
| `bowler` | `object` | 0 |
| `non_striker` | `object` | 0 |
| `batsman_runs` | `int64` | 0 |
| `extra_runs` | `int64` | 0 |
| `total_runs` | `int64` | 0 |
| `extras_type` | `object` | 246,795 |
| `is_wicket` | `int64` | 0 |
| `player_dismissed` | `object` | 247,970 |
| `dismissal_kind` | `object` | 247,970 |
| `fielder` | `object` | 251,566 |

### CSV column names

`match_id`, `inning`, `batting_team`, `bowling_team`, `over`, `ball`, `batter`, `bowler`, `non_striker`, `batsman_runs`, `extra_runs`, `total_runs`, `extras_type`, `is_wicket`, `player_dismissed`, `dismissal_kind`, `fielder`

## Domain checks

- `over` min/max: **0 / 19**; null/unparseable: 0.
- Distinct `season` values (as stored):

`2007/08`, `2009`, `2009/10`, `2011`, `2012`, `2013`, `2014`, `2015`, `2016`, `2017`, `2018`, `2019`, `2020/21`, `2021`, `2022`, `2023`, `2024`

- Match calendar years by source `season` label (used for the normalized MongoDB season key):

| Source season | Match year min | Match year max |
|---|---:|---:|
| 2007/08 | 2008 | 2008 |
| 2009 | 2009 | 2009 |
| 2009/10 | 2010 | 2010 |
| 2011 | 2011 | 2011 |
| 2012 | 2012 | 2012 |
| 2013 | 2013 | 2013 |
| 2014 | 2014 | 2014 |
| 2015 | 2015 | 2015 |
| 2016 | 2016 | 2016 |
| 2017 | 2017 | 2017 |
| 2018 | 2018 | 2018 |
| 2019 | 2019 | 2019 |
| 2020/21 | 2020 | 2020 |
| 2021 | 2021 | 2021 |
| 2022 | 2022 | 2022 |
| 2023 | 2023 | 2023 |
| 2024 | 2024 | 2024 |

- Distinct team/franchise names across available team fields:

`Chennai Super Kings`, `Deccan Chargers`, `Delhi Capitals`, `Delhi Daredevils`, `Gujarat Lions`, `Gujarat Titans`, `Kings XI Punjab`, `Kochi Tuskers Kerala`, `Kolkata Knight Riders`, `Lucknow Super Giants`, `Mumbai Indians`, `Pune Warriors`, `Punjab Kings`, `Rajasthan Royals`, `Rising Pune Supergiant`, `Rising Pune Supergiants`, `Royal Challengers Bangalore`, `Royal Challengers Bengaluru`, `Sunrisers Hyderabad`

- Distinct non-null venues: **58**

`Arun Jaitley Stadium`, `Arun Jaitley Stadium, Delhi`, `Barabati Stadium`, `Barsapara Cricket Stadium, Guwahati`, `Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow`, `Brabourne Stadium`, `Brabourne Stadium, Mumbai`, `Buffalo Park`, `De Beers Diamond Oval`, `Dr DY Patil Sports Academy`, `Dr DY Patil Sports Academy, Mumbai`, `Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium`, `Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam`, `Dubai International Cricket Stadium`, `Eden Gardens`, `Eden Gardens, Kolkata`, `Feroz Shah Kotla`, `Green Park`, `Himachal Pradesh Cricket Association Stadium`, `Himachal Pradesh Cricket Association Stadium, Dharamsala`, `Holkar Cricket Stadium`, `JSCA International Stadium Complex`, `Kingsmead`, `M Chinnaswamy Stadium`, `M Chinnaswamy Stadium, Bengaluru`, `M.Chinnaswamy Stadium`, `MA Chidambaram Stadium`, `MA Chidambaram Stadium, Chepauk`, `MA Chidambaram Stadium, Chepauk, Chennai`, `Maharaja Yadavindra Singh International Cricket Stadium, Mullanpur`, `Maharashtra Cricket Association Stadium`, `Maharashtra Cricket Association Stadium, Pune`, `Narendra Modi Stadium, Ahmedabad`, `Nehru Stadium`, `New Wanderers Stadium`, `Newlands`, `OUTsurance Oval`, `Punjab Cricket Association IS Bindra Stadium`, `Punjab Cricket Association IS Bindra Stadium, Mohali`, `Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh`, `Punjab Cricket Association Stadium, Mohali`, `Rajiv Gandhi International Stadium`, `Rajiv Gandhi International Stadium, Uppal`, `Rajiv Gandhi International Stadium, Uppal, Hyderabad`, `Sardar Patel Stadium, Motera`, `Saurashtra Cricket Association Stadium`, `Sawai Mansingh Stadium`, `Sawai Mansingh Stadium, Jaipur`, `Shaheed Veer Narayan Singh International Stadium`, `Sharjah Cricket Stadium`, `Sheikh Zayed Stadium`, `St George's Park`, `Subrata Roy Sahara Stadium`, `SuperSport Park`, `Vidarbha Cricket Association Stadium, Jamtha`, `Wankhede Stadium`, `Wankhede Stadium, Mumbai`, `Zayed Cricket Stadium, Abu Dhabi`

### Top 10 batters by delivery records

Count is delivery rows attributed to the batter (a practical balls-faced proxy; wides are not removed at this profiling stage).

| Batter | Delivery rows |
|---|---:|
| V Kohli | 6,236 |
| S Dhawan | 5,483 |
| RG Sharma | 5,183 |
| DA Warner | 4,849 |
| SK Raina | 4,177 |
| MS Dhoni | 3,947 |
| RV Uthappa | 3,927 |
| AM Rahane | 3,858 |
| KD Karthik | 3,687 |
| KL Rahul | 3,578 |

## Expected versus observed columns

The import and analysis scripts must use the observed names listed above. Any absent or differently named expected fields should be handled explicitly before import.
