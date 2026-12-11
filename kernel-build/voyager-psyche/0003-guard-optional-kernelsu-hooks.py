#!/usr/bin/env python3
"""Guard Voyager's optional KernelSU hooks in a CONFIG_KSU-disabled build.

Fail closed if the pinned source no longer matches the expected call sites.
Only declarations and calls are guarded; the CONFIG_KSU-enabled path is unchanged.
"""
from pathlib import Path

# The workflow invokes this script after changing into the cloned Voyager tree.
# Resolve paths from that working directory, not from the recipe repository.
ROOT = Path.cwd()
if not (ROOT / "fs/open.c").is_file() or not (ROOT / ".git").exists():
    raise SystemExit(f"Expected to run from the Voyager source root, got: {ROOT}")

CHANGES = {
    "fs/open.c": [
        (
            "extern int ksu_handle_faccessat(int *dfd, const char __user **filename_user, int *mode,\n\t\t\t int *flags);",
            "#ifdef CONFIG_KSU\nextern int ksu_handle_faccessat(int *dfd, const char __user **filename_user, int *mode,\n\t\t\t int *flags);\n#endif",
        ),
        (
            "\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);",
            "#ifdef CONFIG_KSU\n\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n#endif",
        ),
    ],
    "fs/read_write.c": [
        (
            "extern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr,\n\t\t\tsize_t *count_ptr, loff_t **pos);",
            "#ifdef CONFIG_KSU\nextern int ksu_handle_vfs_read(struct file **file_ptr, char __user **buf_ptr,\n\t\t\tsize_t *count_ptr, loff_t **pos);\n#endif",
        ),
        (
            "\tksu_handle_vfs_read(&file, &buf, &count, &pos);",
            "#ifdef CONFIG_KSU\n\tksu_handle_vfs_read(&file, &buf, &count, &pos);\n#endif",
        ),
    ],
    "fs/stat.c": [
        (
            "extern int ksu_handle_stat(int *dfd, const char __user **filename_user, int *flags);",
            "#ifdef CONFIG_KSU\nextern int ksu_handle_stat(int *dfd, const char __user **filename_user, int *flags);\n#endif",
        ),
        (
            "\tksu_handle_stat(&dfd, &filename, &flags);",
            "#ifdef CONFIG_KSU\n\tksu_handle_stat(&dfd, &filename, &flags);\n#endif",
        ),
    ],
    "fs/exec.c": [
        (
            "extern int ksu_handle_execveat(int *fd, struct filename **filename_ptr, void *argv,\n\t\t\tvoid *envp, int *flags);",
            "#ifdef CONFIG_KSU\nextern int ksu_handle_execveat(int *fd, struct filename **filename_ptr, void *argv,\n\t\t\tvoid *envp, int *flags);\n#endif",
        ),
        (
            "\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);",
            "#ifdef CONFIG_KSU\n\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n#endif",
        ),
    ],
}

for relative, replacements in CHANGES.items():
    path = ROOT / relative
    source = path.read_text()
    for old, new in replacements:
        count = source.count(old)
        if count != 1:
            raise SystemExit(f"{relative}: expected one exact match, found {count}: {old!r}")
        source = source.replace(old, new, 1)
    path.write_text(source)
    print(f"Guarded {len(replacements)} optional KernelSU hook(s) in {relative}")

print("KernelSU hook guard completed.")
