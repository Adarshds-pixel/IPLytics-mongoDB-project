# Backup and restore

Run these commands from the project folder with MongoDB running and the MongoDB Database Tools (`mongodump` and `mongorestore`) installed.

Create a compressed backup of the project database:

```powershell
mongodump --uri="mongodb://localhost:27017" --db=IPLytics --archive="ipl_backup.archive.gz" --gzip
```

Restore it into the same database, replacing collections from the archive:

```powershell
mongorestore --uri="mongodb://localhost:27017" --db=IPLytics --archive="ipl_backup.archive.gz" --gzip --drop
```

On Linux or macOS, use the same commands in a terminal. Keep backup archives outside source control because they can be large and contain the complete database.
