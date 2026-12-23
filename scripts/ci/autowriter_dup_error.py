# _is_duplicate_error decides whether to fall into the dedup-recovery
# branch in insert_synced_item. Misclassifying any error here would
# either (a) hide a real schema problem behind silent dedup, or
# (b) crash the sync on a real duplicate. The substring scan is
# intentionally permissive because supabase-py wraps PostgREST
# errors in several shapes; tests pin down the exact shapes we
# rely on.
import sync_truth_vault_baokuan_to_autowriter_items as s

class _E(Exception):
    def __init__(self, msg, code=None):
        super().__init__(msg)
        if code: self.code = code

# Yes-paths (must return True)
assert s._is_duplicate_error(_E("duplicate key value violates unique constraint"))
assert s._is_duplicate_error(_E("err 23505 something"))
assert s._is_duplicate_error(_E("any text", code="23505"))
print("  ✓ detects 23505 substring + .code")

# No-paths (must return False) — important: an FK violation or
# permission denied must NOT be silently swallowed as "dedup"
assert not s._is_duplicate_error(_E("permission denied"))
assert not s._is_duplicate_error(_E("violates foreign key constraint", code="23503"))
assert not s._is_duplicate_error(_E("connection refused"))
# "duplicate" word alone (not in "duplicate key value violates" phrase)
# must NOT trigger the dedup path. The 42P01 code is "table does not
# exist" — a real failure we'd want to surface, not swallow.
assert not s._is_duplicate_error(_E("relation does not exist; duplicate references unsupported", code="42P01"))
print("  ✓ does not false-positive on FK / permission / network errors")
print("\nautowriter dup detection: 2/2 groups passed")
