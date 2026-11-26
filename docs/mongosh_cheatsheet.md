# MongoDB shell CRUD cheatsheet

Select the project's database:

```javascript
use IPLytics
```

Create a demo match:

```javascript
db.matches.insertOne({
  id: -999999001,
  season: 2026,
  date: ISODate("2026-01-01"),
  venue: "Demo Ground",
  team1: "Chennai Super Kings",
  team2: "Mumbai Indians",
  winner: "Chennai Super Kings",
  demo_record: true
})
```

Read selected fields for demo records, newest first:

```javascript
db.matches.find(
  { demo_record: true },
  { _id: 0, id: 1, season: 1, winner: 1 }
).sort({ date: -1 })
```

Update one document and then update all matching demo documents:

```javascript
db.matches.updateOne(
  { id: -999999001 },
  { $set: { review_note: "updated by CRUD demo" } }
)
db.matches.updateMany(
  { demo_record: true },
  { $set: { cleanup_ready: true } }
)
```

Delete temporary demo documents:

```javascript
db.matches.deleteMany({ demo_record: true })
```

The Python demo performs these operations and removes its marked record even if a later step fails.
