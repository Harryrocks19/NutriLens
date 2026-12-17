# NutriLens — Supabase Backup and Recovery Procedure

## ⚠️ Important: Supabase Free Tier Backup Limitations

**Supabase Free tier does NOT include automatic daily backups.**

| Backup Type | Supabase Free | Supabase Paid |
|-------------|--------------|---------------|
| Automatic daily database backups | ❌ Not included | ✅ Included |
| Point-in-time recovery | ❌ Not included | ✅ Included |
| Manual database backup | ✅ Via `pg_dump` | ✅ Via `pg_dump` |
| Storage object backups | ❌ Not included | ❌ Not included |

**Database backups do NOT automatically back up Supabase Storage objects.**
Images stored in the `product-images` bucket are separate from the PostgreSQL database and require separate backup procedures.

---

## Manual Database Backup Procedure

### 1. Get Supabase Connection Details

From Supabase Dashboard → Settings → Database, copy the connection string:

```
postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
```

### 2. Create a Manual Backup

```bash
# Set your connection string
export DATABASE_URL="postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres"

# Create backup
pg_dump "$DATABASE_URL" > nutrilens_backup_$(date +%Y%m%d_%H%M%S).sql

# Verify backup file was created
ls -la nutrilens_backup_*.sql
```

### 3. Restore from Backup

```bash
# Restore to a new or existing Supabase database
psql "$DATABASE_URL" < nutrilens_backup_<timestamp>.sql
```

**Note:** Restoring will overwrite existing data. Only restore to a fresh database or one you intend to replace.

---

## Storage Object Backup Procedure

Supabase Storage objects (food product images) are NOT covered by database backups.

### Option A: Download Images Manually

```bash
# List all objects in the bucket (requires service-role key)
# Use Supabase Dashboard → Storage → product-images → Download individual files

# Or use the Supabase CLI:
supabase storage ls product-images --output json > storage_inventory.json
```

### Option B: Client-Side Backup

The Flutter mobile app already downloads images via signed URLs when viewing scans. Users who want to preserve images should export their scan data from the app.

---

## Recommended Backup Schedule

| Frequency | Procedure |
|-----------|-----------|
| Weekly | Run `pg_dump` manually and store the `.sql` file securely |
| Before major changes | Always backup before running migrations or code deployments |
| After data import | Backup after seeding products or nutrition data |

---

## Disaster Recovery Steps

1. **Create new Supabase project** (if original is lost)
2. **Run migrations**: `alembic upgrade head` (with `DATABASE_URL` pointing to new Supabase)
3. **Restore database**: `psql "$DATABASE_URL" < backup.sql`
4. **Recreate Storage bucket**: `product-images` (private, with RLS policies)
5. **Re-upload images**: From client-side backups or re-scan product labels
6. **Update Flutter app**: Point to new backend URL if changed
