#!/usr/bin/env python3
"""Adapt legacy mm/swap.c call sites to this tree's two-argument LRU_GEN helpers.

The pinned Voyager tree already defines add/del_page_to_lru_list(page, lruvec)
and a one-argument mm_lru_insertion tracepoint in mm_inline.h/pagemap.h, but
mm/swap.c still uses the pre-backport three-argument API. Fail closed if the
expected source shape changes.
"""
from pathlib import Path

path = Path("mm/swap.c")
src = path.read_text()

def sub(old, new, count=1):
    global src
    actual = src.count(old)
    if actual != count:
        raise SystemExit(f"Expected {count} occurrence(s), found {actual}: {old!r}")
    src = src.replace(old, new)

sub("del_page_from_lru_list(page, lruvec, page_off_lru(page));",
    "del_page_from_lru_list(page, lruvec);", 2)
sub("del_page_from_lru_list(page, lruvec, page_lru(page));",
    "del_page_from_lru_list(page, lruvec);")
sub("add_page_to_lru_list_tail(page, lruvec, page_lru(page));",
    "add_page_to_lru_list_tail(page, lruvec);")

sub("""\t\tint lru = page_lru_base_type(page);

\t\tdel_page_from_lru_list(page, lruvec, lru);
\t\tSetPageActive(page);
\t\tlru += LRU_ACTIVE;
\t\tadd_page_to_lru_list(page, lruvec, lru);""",
"""\t\tdel_page_from_lru_list(page, lruvec);
\t\tSetPageActive(page);
\t\tadd_page_to_lru_list(page, lruvec);""")

sub("""\tlru = page_lru_base_type(page);

\tdel_page_from_lru_list(page, lruvec, lru + active);""",
"""\tlru = page_is_file_cache(page) ? LRU_INACTIVE_FILE : LRU_INACTIVE_ANON;

\tdel_page_from_lru_list(page, lruvec);""")
sub("\tadd_page_to_lru_list(page, lruvec, lru);",
    "\tadd_page_to_lru_list(page, lruvec);", 2)

sub("""\t\tbool active = PageActive(page);

\t\tdel_page_from_lru_list(page, lruvec,
\t\t\t\t       LRU_INACTIVE_ANON + active);""",
"""\t\tdel_page_from_lru_list(page, lruvec);""")
sub("\t\tadd_page_to_lru_list(page, lruvec, LRU_INACTIVE_FILE);",
    "\t\tadd_page_to_lru_list(page, lruvec);")
sub("\t\t\tadd_page_to_lru_list(page_tail, lruvec, page_lru(page_tail));",
    "\t\t\tadd_page_to_lru_list(page_tail, lruvec);")

sub("""\tenum lru_list lru;
\tint was_unevictable = TestClearPageUnevictable(page);""",
"""\tint was_unevictable = TestClearPageUnevictable(page);""")
sub("""\tif (page_evictable(page)) {
\t\tlru = page_lru(page);
\t\tupdate_page_reclaim_stat""",
"""\tif (page_evictable(page)) {
\t\tupdate_page_reclaim_stat""")
sub("""\t} else {
\t\tlru = LRU_UNEVICTABLE;
\t\tClearPageActive(page);""",
"""\t} else {
\t\tClearPageActive(page);""")
sub("\tadd_page_to_lru_list(page, lruvec, lru);",
    "\tadd_page_to_lru_list(page, lruvec);")
sub("\ttrace_mm_lru_insertion(page, lru);",
    "\ttrace_mm_lru_insertion(page);")

for obsolete in ("page_lru_base_type", "page_off_lru"):
    if obsolete in src:
        raise SystemExit(f"Unconverted legacy LRU helper remains: {obsolete}")
if "trace_mm_lru_insertion(page, lru)" in src:
    raise SystemExit("Legacy two-argument LRU insertion tracepoint remains")

path.write_text(src)
print("Applied LRU_GEN API compatibility update to mm/swap.c")
