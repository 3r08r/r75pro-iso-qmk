"""The two patched builds of the DFU tool (tools/build-wb32.sh)."""
import os
import re
import subprocess
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# Runs the tool's real page loop against a fake 256 KB chip and prints every erased page.
HARNESS = r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define FLASH_PAGE_SIZE 256
#define EX_USAGE 64
#define errx(code, ...) exit(code)
typedef struct dfu_dev dfu_dev_t;
static uint8_t chip[0x40000 + 0x1000];
static int fn_read_data(dfu_dev_t *p, uint32_t a, uint8_t *b, uint32_t n) { memcpy(b, chip + a - 0x08000000, n); return 0; }
static void fn_erase_pages(dfu_dev_t *p, uint32_t a, uint32_t n) { printf("%u\n", a - 0x08000000); }
static void fn_program_page(dfu_dev_t *p, uint32_t a, uint8_t *d, uint32_t o, uint32_t n) { memcpy(chip + a - 0x08000000, d + o, n); }
/*FUNCTION*/
int main(int argc, char **argv)
{
    uint32_t len = strtoul(argv[1], 0, 0);
    uint8_t *data = malloc(len);
    memset(data, 0xAB, len);
    write_fm_to_flash(0, 0x08000000, data, len);
    return memcmp(chip, data, len) != 0;
}
"""


def binary_text(name):
    path = os.path.join(ROOT, "tools", name, name)
    assert os.path.exists(path), f"{path} missing - run tools/build-wb32.sh"
    with open(path, "rb") as f:
        return f.read()


class Wb32ToolsTest(unittest.TestCase):
    def test_readonly_build_blocks_erase_program_unprotect(self):
        self.assertEqual(binary_text("wb32-readonly").count(b"READ-ONLY BUILD"), 3)

    def test_flash_build_blocks_only_unprotect(self):
        data = binary_text("wb32-flash")
        self.assertEqual(data.count(b"UNPROTECT BLOCKED"), 1)
        self.assertEqual(data.count(b"READ-ONLY BUILD"), 0)

    def test_flash_build_touches_exactly_the_pages_of_the_file(self):
        source = os.environ.get("DFUFW_C") or os.path.join(ROOT, "build", "wb32", "flash", "src_common", "dfufw.c")
        assert os.path.exists(source), f"{source} missing - run tools/build-wb32.sh"
        with open(source) as f:
            function = re.search(r"^void write_fm_to_flash\(.*?^}", f.read(), re.M | re.S).group(0)
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "h.c"), "w") as f:
                f.write(HARNESS.replace("/*FUNCTION*/", function))
            subprocess.run(["gcc", "-o", "h", "h.c"], cwd=tmp, check=True)
            for length in (300, 512, 262144):
                with self.subTest(length=length):
                    out = subprocess.run([os.path.join(tmp, "h"), str(length)], capture_output=True,
                                         text=True, check=True).stdout.split()
                    self.assertEqual([int(a) for a in out], list(range(0, length, 256)))


if __name__ == "__main__":
    unittest.main()
