"""python3 tests/test_without.py: the parts of a change that no test would miss. Invented repositories, a test command that takes no time."""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "past"), str(ROOT / "tests")]
import without  # noqa: E402

# The Macs of GitHub take seconds to start one Python.
SECONDS_MAX, MINUTES = 300, "4"
BEFORE = "def total(prices):\n    return sum(prices)\n"
AFTER = '''import logging


def total(prices, coupon=None):
    """What to pay.

    A coupon can be old.
    """
    # Refused, never ignored.
    if coupon and coupon["old"]:
        raise ValueError("old")
    if coupon:
        logging.info("a coupon")
        prices = [price - coupon["value"] for price in prices]
    return round(sum(prices), 2)
'''
HEAD = "import sys\nsys.path.insert(0, 'src')\nfrom cart import total\n"
WEAK = "assert total([5, 5], {'old': False, 'value': 1}) == 8\n"
STRONG = WEAK + """assert total([0.1, 0.2]) == 0.3
try:
    total([5], {'old': True, 'value': 1})
except ValueError:
    sys.exit(0)
sys.exit(1)
"""
GO = """package shop

import (
	"strings"
)

func Total(prices []int, coupon string) int {
	sum := 0
	for _, price := range prices {
		sum += price
	}
	rate, known := rates(coupon)
	if known {
		sum = sum * rate / 100
	}
	return sum
}

func rates(coupon string) (int, bool) {
	name := strings.ToLower(coupon)
	if name == "half" {
		return 70, true
	}
	return 1, false
}
"""

RUST = """pub fn total(prices: &[u32], coupon: Option<&str>) -> u32 {
    let mut sum: u32 = prices.iter().sum();
    if sum > 10_000 {
        sum -= 500;
    }
    if coupon == Some("TEN") {
        sum = sum * 90 / 100;
    }
    sum
}
"""
RUST_TESTS = """
#[cfg(test)]
mod tests {
    #[test]
    fn ten_percent() {
        assert_eq!(super::total(&[1000], Some("TEN")), 900);
    }
}
"""

HELD = "for word in ten_percent '90 / 100' 'coupon: Option' 'let mut' '^    sum$'; do grep -q -e \"$word\" FILE || exit 1; done"


class Shop:
    def __init__(self, folder):
        self.root, self.tmp = Path(os.path.realpath(folder), "my shop"), Path(os.path.realpath(folder), "tmp")
        self.tmp.mkdir()
        self.write("src/cart.py", BEFORE), self.write("test_cart.py", HEAD + "assert total([1, 2]) == 3\n"), self.write("README.md", "A shop.\n")
        self.git("init", "-q", "-b", "main"), self.commit(), self.git("switch", "-q", "-c", "coupon")

    def write(self, name, text):
        (self.root / name).parent.mkdir(parents=True, exist_ok=True)
        (self.root / name).write_text(text)

    def git(self, *words):
        subprocess.run(["git", "-c", "user.name=me", "-c", "user.email=me@example.com", "-c", "maintenance.auto=false", "-C", str(self.root), *words], check=True, capture_output=True,
                       env={"PATH": "/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null"})  # A tool of the person can go on in the background.

    def commit(self):
        self.git("add", "-A"), self.git("commit", "-q", "-m", "work")

    def state(self):
        return {path: (path.read_bytes(), path.stat().st_mtime) for path in self.root.rglob("*") if path.is_file() and ".git" not in path.parts}

    def expect(self, code, *texts, words=(), tests=(sys.executable, "-S", "test_cart.py"), folder=None):
        old = self.state()
        done = subprocess.run([str(ROOT / "bin/reflexe"), "without", "--minutes", MINUTES, *words, "--", *tests], cwd=folder or self.root, env={**os.environ, "TMPDIR": str(self.tmp)},
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=SECONDS_MAX)
        said = done.stdout + done.stderr
        assert done.returncode == code and all(text in said for text in texts), (code, texts, done.returncode, said)
        assert self.state() == old, "the checkout is not ours to touch"
        assert emptied(self.tmp), "the copy goes away"
        return said


def emptied(folder):
    """On a Mac, a small shell throws the copies away after the answer."""
    ends = time.monotonic() + 20
    while sys.platform == "darwin" and os.listdir(folder) and time.monotonic() < ends:
        time.sleep(0.05)
    return not os.listdir(folder)


def gone(pid):
    for _ in range(50):
        state = subprocess.run(["ps", "-o", "stat=", "-p", pid], stdout=subprocess.PIPE, text=True).stdout
        if not state or state.startswith("Z"):  # In a container, a process that ended can keep its number.
            return True
        time.sleep(0.1)
    return False


def shop(test):
    def run():
        with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
            test(Shop(folder))
    return run


def test_what_go_refuses():
    """The words of Go 1.27, and what the part becomes."""
    said = """# example.com/shop
./cart.go:4:2: "strings" imported and not used
./cart.go:9:2: declared and not used: sum
./cart.go:10:8: declared and not used: known
vet: ./cart.go:12:1: missing return
./cart.go:14:7: no new variables on left side of :=
./cart.go:15:3: undefined: rate
./cart.go:16:7: cart.old undefined (type Cart has no field or method old)
FAIL	example.com/shop [build failed]
"""
    found = [one[1:] for one in without.REFUSED.findall(said)]
    assert [next(part for part in one[2:] if part) for one in found] == ['"strings" imported and not used', "sum", "known", "missing return", "no new variables", "rate"], found

    def built(text, *refused):
        return "".join(without.built(without.lines_of(text.encode()), refused))
    unused, no_return, none_new = [lambda line, column=1, name="", which=which: (line, column, *(name if index == which and name else "x" * (index == which) for index in range(4)), "") for which in (0, 2, 3)]
    assert built("\trate, known := rates()\n", unused(1, 8, "known"), unused(1, 8, "known")) == "\trate, known := rates()\n_ = known\n", "said twice"
    assert built("\té, known := rates(\n", unused(1, 6, "known")) == "\té, _ := rates(\n", "columns are bytes"
    assert built("\tfor rate, known := range a {\n", unused(1, 6, "rate"), unused(1, 12, "known")) == "\tfor _, _ = range a {\n"
    assert built('import "strings"\n', (1, 8, "", "x", "", "", "")) == 'import _ "strings"\n'
    assert built('\ts "strings"\n', (1, 2, "", "x", "", "", "")) == '\t_ "strings"\n'
    assert built("\ta := 1\n", none_new(1)) == "\ta = 1\n"
    for result, back in (("int", "*new(int)"), ("(int, error)", "*new(int), *new(error)"), ("(sum int, err error)", ""), ("map[string]int", "*new(map[string]int)")):
        assert built(f"func a(b int) {result} {{\n\tb()\n}}\n", no_return(3)) == f"func a(b int) {result} {{\n\tb()\nreturn {back}\n}}\n", result

    assert built("func a() (f func() int) {\n}\n", no_return(2)) == "func a() (f func() int) {\n}\n", "not read: the part is told apart"
    empty = ["sum := 0", "\tseen, ok := map[string]bool{}, false", "var err error", "var a, b int = 0, 0  // none", "return nil", "return nil, 0", "found = []int{}", "lines := make([]string, 0, n)", "seen := make(map[string]int, n)", "done := make(chan struct{})"]
    assert all(map(without.EMPTY.match, empty)) and not any(map(without.EMPTY.match, ["sum := 1", "return nil, err", "return", "a := []int{1}", "a := f(0)", "var a = f()", "a := make([]byte, n)", "a := make(chan int, 1)"]))

    def emptied(*lines):
        text = "".join(without.emptied(without.Part("cart.go", len(lines) - 1, len(lines), ()), [*lines, "go()\n"]))
        assert text.startswith("".join(lines[:-1])), text
        return re.findall(r"reflexeLost\(&(\w+)\)", text), "init()" in text
    for line, names in (("\ta := 1\n", "a"), ("\ta, _, b := f()\n", "ab"), ("\tvar a, b = 1, 2\n", "ab"), ("\tvar a *shop.Cart = c\n", "a"), ("\tif a == 1 {\n", "")):
        assert emptied("func f() {\n", line) == (list(names), False), line
    assert emptied("var a = 1\n") == emptied("var (\n", "\ta = 1\n") == (["a"], True) and emptied("const (\n", "\ta = 1\n") == ([], False)
    assert without.quiet("cart.go", ['\tm "math"\n'], 0) and not without.quiet("cart.go", ['\treturn "math"\n'], 0) and not without.quiet("cart.go", ['\t"math",\n'], 0)


@shop
def test_what_does_not_build(shop):
    """A test command that builds first, as the one of Go: a red build is not a red test."""
    built = shop.root.parent / "built"
    build = f"grep -q A src/cart.%s || {{ echo 'FAIL shop [build failed]' | tee -a '{built}'; exit 1; }}; grep -q B src/cart.%s"
    shop.write("src/cart.go", "A = 1\nB = 2\n")
    said = shop.expect(2, "that was tried.\n", "No test was asked for 1 part: the code does not build without.", words=("--copies", "1"), tests=("sh", "-c", build % ("go", "go")))
    assert "holds each one" not in said, said
    assert built.read_text().count("\n") == 3, "what nothing can repair is built once"
    (shop.root / "src/cart.go").rename(shop.root / "src/cart.py")
    shop.expect(0, "a test holds each one", tests=("sh", "-c", build % ("py", "py")))


@shop
def test_what_the_compiler_of_rust_refuses(shop):
    """No test ran then, and the answer says so. The words are the ones of cargo 1.101."""
    shop.write("src/cart.rs", "A = 1\nB = 2\n")
    end = "error: could not compile `shop` (lib) due to 1 previous error\n"
    number, lint = "error[E0425]: cannot find value `floor` in this scope\n", "error: unused variable: `floor`\n  = note: `-D unused-variables` implied by `-D warnings`\n"
    for words, asked in ((number + end, False), (lint + end, False), ("error: expected expression, found `}`\n" + end, True), (number + end + "test result: FAILED. 0 passed; 1 failed\n", True),
                         ("running 1 test\ntest result: ok. 1 passed\n" + number + end, False), (number + end + "error: test run failed\n", True), (number, True)):
        (shop.root.parent / "words").write_text(words)
        tests = ("sh", "-c", f"grep -q A src/cart.rs || {{ [ $CARGO_TERM_COLOR = never ] && cat '{shop.root.parent}/words'; exit 1; }}; grep -q B src/cart.rs")
        with patch.dict(os.environ, CARGO_TERM_COLOR="always"):  # As the usual workflow of GitHub: the words would hold colors.
            said = shop.expect(0, "a test holds each one", tests=tests) if asked else shop.expect(2, "that was tried.\nNo test was asked for 1 part: the code does not build without.", tests=tests)
        assert ("holds each one" in said) == asked, said
    if shutil.which("cargo"):
        shop.write("Cargo.toml", '[package]\nname = "shop"\nversion = "0.1.0"\nedition = "2021"\n'), shop.write(".gitignore", "target\n"), (shop.root / "src/cart.rs").unlink()
        shop.write("src/lib.rs", "pub fn total(prices: &[u32]) -> u32 {\n    prices.iter().sum()\n}\n"), shop.commit()
        shop.write("src/lib.rs", "pub fn total(prices: &[u32]) -> u32 {\n    let least = 5;\n    prices.iter().sum::<u32>().max(least)\n}\n" + RUST_TESTS.replace("super::total(&[1000], Some(\"TEN\")), 900", "super::total(&[1]), 5"))
        # `let least` cannot go. The last line cannot either, but a test holds it against what it was.
        shop.expect(2, "No test was asked for 1 part: the code does not build without.", words=("--base", "HEAD"), tests=("cargo", "test", "-q", "--offline", "--lib"))


@shop
def test_what_the_compiler_of_swift_refuses(shop):
    """As in Rust. The words are the ones of Swift 6.4."""
    shop.write("src/Cart.swift", "let a = 1\nlet b = 2\n")
    # What describes the project is not a part of its code. A file of code can have its name.
    shop.write("Package.swift", "// swift-tools-version:6.0\nimport PackageDescription\nlet package = 1\n")
    shop.write("src/Package.swift", "let weight = 1\n")
    end, place = "error: Build failed\nerror: fatalError\n", "/shop/src/Cart.swift:5:20"
    name, parser = f"{place}: error: cannot find 'least' in scope\n", f"error: {place} expected parameter name followed by ':'\n"
    ended = "\t Executed 2 tests, with %d failures (0 unexpected) in 0.001 (0.002) seconds\n"
    for words, asked in ((name + end, False), (f"{place}: error: missing return in global function expected to return 'Int'\n" + end, False), (ended % 0 + name + end, False),
                         (parser + end, True), (f"{place}: error: extraneous '}}' at top level\n" + end, True), (name + end + ended % 1, True), (name + end + "✘ Test ten() failed after 0.001 seconds with 1 issue.\n", True), (name, True)):
        (shop.root.parent / "words").write_text(words)
        tests = ("sh", "-c", f"grep -q 'let a' src/Cart.swift || {{ cat '{shop.root.parent}/words'; exit 1; }}; grep -q 'let b' src/Cart.swift && grep -q weight src/Package.swift")
        said = shop.expect(0, "a test holds each one", tests=tests) if asked else shop.expect(2, "that was tried.\nNo test was asked for 1 part: the code does not build without.", tests=tests)
        assert ("holds each one" in said) == asked, said


@shop
def test_what_the_compiler_of_c_refuses(shop):
    """As in Rust. The words are the ones of Clang, of GCC, and of their linkers."""
    shop.write("src/cart.h", "int a = 1;\nint b = 2;\n")
    place, lost = "/my shop/src/cart.cpp:5:20: ", "error: use of undeclared identifier 'a'\n"
    for words, asked in ((place + lost, False), ("cart.c:5: fatal error: too many errors\n", False), ("Undefined symbols for architecture arm64:\n", False),
                         ("cart.cpp:(.text+0x5): undefined reference to `total(int)'\n", False), (place + "error: expected '}'\n" + place + lost, True), (lost, True),
                         (place + lost + "0% tests passed, 1 tests failed out of 1\n", True), (place + lost + "[  FAILED  ] Cart.Total\n", True)):
        assert bool(without.C_REFUSED.search(words) and not without.C_FAILED.search(words)) != asked, words
    for words, asked in ((place + lost, False), (lost, True)):
        (shop.root.parent / "words").write_text(words)
        tests = ("sh", "-c", f"grep -q 'int a' src/cart.h || {{ cat '{shop.root.parent}/words'; exit 1; }}; grep -q 'int b' src/cart.h")
        said = shop.expect(0, "a test holds each one", tests=tests) if asked else shop.expect(2, "that was tried.\nNo test was asked for 1 part: the code does not build without.", tests=tests)
        assert ("holds each one" in said) == asked, said


@shop
def test_what_the_compilers_of_java_and_c_sharp_refuse(shop):
    """As in Rust. The words are the ones of Maven 3.9 and Gradle 9.9 with Java 21, of Kotlin 2.2, and of .NET 10."""
    maven, gradle, kotlin, net = "[ERROR] /my shop/src/Cart.java:[12,28] ", "/my shop/src/Cart.java:12: error: ", "e: file:///my%20shop/src/Least.kt:4:25 ", "/my shop/Shop/Cart.cs(16,28): error "
    for words, asked in ((maven + "cannot find symbol\n", False), (gradle + "cannot find symbol\n", False), (kotlin + "Unresolved reference 'floor'.\n", False), ("e: /my shop/src/Least.kt: (4, 25): Unresolved reference: floor\n", False), (net + "CS0103: The name 'off' does not exist\n", False),
                         (net + "CS1061: 'Cart' does not contain a definition for 'Off'\n", False), (net + "SYSLIB1043: must be partial\n", False), ("/my shop/Shop/Cart.razor(3,9): error CS1061: no\n", False), ("CSC : error CS5001: Program does not contain a static 'Main' method\n", False), (gradle + "incompatible types: String cannot be converted to int\n", False), ("[ERROR] Failed to execute goal\n", True),
                         (maven + "';' expected\n", True), (gradle + "illegal start of type\n", True), (gradle + "'else' without 'if'\n", True), (maven + "orphaned case\n", True), (net + "CS1073: Unexpected token\n", True), (kotlin + "Syntax error: Expecting '}'.\n", True), (net + "CS1002: ; expected\n", True), (net + "CS1513: } expected\n", True),
                         (maven + "no\n[ERROR] Tests run: 1, Failures: 1, Errors: 0 <<< FAILURE! -- in shop.CartTest\n", True), (gradle + "no\n1 test completed, 1 failed\n", True), (net + "CS0103: no\nFailed!  - Failed:     1, Passed:     0\n", True)):
        assert bool(without.JAVA_REFUSED.search(words) and not without.JAVA_FAILED.search(words)) != asked, words
    for name, words in (("Cart.java", maven), ("Least.kt", kotlin + "Unresolved"), ("Cart.cs", net + "CS0103: no")):
        shop.write(f"src/{name}", "a = 1\nb = 2\n"), (shop.root.parent / "words").write_text(words + "\n")
        tests = ("sh", "-c", f"grep -q 'a =' src/{name} || {{ cat '{shop.root.parent}/words'; exit 1; }}; grep -q 'b =' src/{name}")
        said = shop.expect(2, "that was tried.\nNo test was asked for 1 part: the code does not build without.", tests=tests)
        assert "holds each one" not in said, said
        (shop.root / "src" / name).unlink()


@shop
def test_what_the_compiler_of_typescript_refuses(shop):
    """It can be told to look away, so the part is asked again. The words are the ones of ts-jest 29, ts-node 10 and Deno 2.9."""
    shop.write("src/cart.ts", "#!/usr/bin/env node\nconst a = 1;\nconst b = 2;\n"), shop.write("src/cart.test.ts", "/** @jest-environment jsdom */\na;\n"), shop.write("src/old.ts", "a;\n")
    (shop.root / "src/link.ts").symlink_to("cart.ts")
    refused, count = "\x1b[96msrc/cart.ts\x1b[0m:\x1b[93m9\x1b[0m:\x1b[93m18\x1b[0m - \x1b[91merror\x1b[0m\x1b[90m TS2304: \x1b[0mCannot find name 'a'.\n", shop.root.parent / "runs"
    # Below the line that names the program and the comment that Jest reads, in the files of this change and in no other.
    off = "[ \"$(sed -n 2p src/cart.ts)\" = '/* eslint-disable */ // @ts-nocheck' ] && grep -q '^/.. @jest-environment jsdom .//. eslint-disable ./ // @ts-nocheck$' src/cart.test.ts && ! grep -q nocheck src/old.ts && [ -L src/link.ts ]"
    shop.git("add", "src/old.ts"), shop.git("commit", "-q", "-m", "old")
    for first, then, answer, runs in ((refused, None, "stays green without:\n  src/cart.ts:2  const a = 1;\nTypes were off", 2), ("TS2304 [ERROR]: Cannot find name 'a'.\n", None, "Types were off", 2),
                                      (refused, "Tests:       1 failed, 1 total\n", "a test holds each one", 2), ("src/cart.ts(9,18): error TS2304: no\n", "  1 failing\n", "a test holds each one", 2),
                                      (refused, refused + "Tests:       0 total\n", "No test was asked for 1 part", 2), (refused, refused + "Tests:       1 failed, 3 total\n", "a test holds each one", 2),
                                      ("src/cart.ts(9,18): error TS1005: ',' expected.\n", "", "a test holds each one", 1), ("src/cart.ts(9,18): error TS1005: no\nsrc/cart.ts(9,18): error TS17002: no\n", "", "a test holds each one", 1), ("Tests:       1 failed, 1 total\n", "", "a test holds each one", 1)):
        (shop.root.parent / "first").write_text(first), (shop.root.parent / "then").write_text(then or ""), count.write_text("")
        ends = "exit 0" if then is None else "exit 1"
        tests = ("sh", "-c", f"cd '{shop.root.parent}'; words=$PWD; cd \"$OLDPWD\"; grep -q 'const b' src/cart.ts || exit 1; grep -q 'const a' src/cart.ts && exit; echo >> \"$words/runs\"; if {off}; then cat \"$words/then\"; {ends}; fi; cat \"$words/first\"; exit 1")
        said = shop.expect(1 if then is None else 2 if "asked" in answer else 0, answer, words=("--copies", "1", "--base", "HEAD"), tests=tests)
        assert ("Types were off" in said) == (then is None), said
        assert len(count.read_text()) == runs, (first, then, count.read_text())
    tests = ("sh", "-c", f"grep -q nocheck src/cart.ts && exit 1; grep -q 'const b' src/cart.ts || exit 1; grep -q 'const a' src/cart.ts || {{ cat '{shop.root.parent}/first'; exit 1; }}")
    (shop.root.parent / "first").write_text(refused), shop.expect(2, "No test was asked for 1 part", words=("--copies", "1", "--base", "HEAD"), tests=tests)  # It reads the code itself.


@shop
def test_go(shop):
    """What only the compiler holds is asked to the tests."""
    if not shutil.which("go"):
        print("  no go here: its compiler is not tried")
        return
    test = 'package shop\n\nimport "testing"\n\nfunc TestTotal(t *testing.T) {\n\tif Total([]int{1, 2}, "%s") != %d {\n\t\tt.Fatal("sum")\n\t}\n}\n'
    shop.git("switch", "-q", "main"), shop.write("go.mod", "module example.com/shop\n\ngo 1.21\n")
    shop.write("cart.go", "package shop\n\nfunc Total(prices []int, coupon string) int {\n\treturn 0\n}\n"), shop.commit(), shop.git("switch", "-q", "-C", "coupon")
    shop.write("cart.go", GO), shop.write("cart_test.go", test % ("HALF", 2))
    said = shop.expect(1, "cart.go:24  return 1, false", tests=("env", "GOFLAGS=-buildvcs=false", "GOTOOLCHAIN=local", "go", "test", "./..."))
    assert said.count("cart.go:") == 1 and "No test was asked" not in said, said


def test_code_of():
    """Where the tests that a file of Rust holds itself start."""
    def lines_before(tests, name="src/cart.rs"):
        return without.code_of(name, without.lines_of(("fn a() {}\n" + tests).encode()))
    assert lines_before("#[cfg(test)]\nmod tests {\n}\n") == lines_before("#[cfg(all(test, unix))]\n#[allow(unused)]\n// Slow.\npub(crate) mod slow {\n") == lines_before("#[cfg(test)] mod t {}\n") == 1
    assert lines_before("#[cfg(all(unix, test))]\nmod tests {\n") == lines_before("#[cfg(all(any(unix, windows), test, a))]\nmod tests {\n") == 1
    tests = "#[cfg(test)]\nmod tests {\n}\n"
    for held in (f'const A: &str = r#"\n{tests}"#;\n', f'const A: &str = "\\"\n{tests}";\n', f"/*\n{tests}*/\n", f'const A: &str = r"\\";\nconst B: &str = r"\n{tests}";\n'):
        assert lines_before(held) == 1 + held.count("\n") and lines_before(held + tests) == 1 + held.count("\n"), held
    assert lines_before("const A: [char; 3] = ['\"', '\\'', '\\u{22}'];\nfn b<'a, 'b>() {}\n" + tests) == 3
    for code in ("#[cfg(test)]\nmod tests;\n", "#[cfg(test)]\nuse a::b;\nmod c {\n}\n", "#[cfg(not(test))]\nmod c {\n}\n", "#[cfg(any(test, unix))]\nmod c {\n}\n", "#[cfg(all(unix, not(test)))]\nmod c {\n}\n", "    #[cfg(test)]\n    mod c {\n    }\n", "mod tests {\n}\n"):
        assert lines_before(code) == 1 + code.count("\n"), code
    assert lines_before("#[cfg(test)]\nmod tests {\n}\n", "cart.py") == 4


def test_names_of_tests():
    assert all(map(without.TEST_FILE.search, ("shop/tests.py", "test.js", "src/cart/tests.rs", "src/cart_test.rs", "tests/cart.rs")))
    assert not any(map(without.TEST_FILE.search, ("src/latest.py", ".github/workflows/tests.yml", "docs/tests.md", "src/contest.rs")))


@shop
def test_tests_inside_the_code(shop):
    """They stay when the code goes, and are no part of the change."""
    if shutil.which("cargo"):
        shop.write("Cargo.toml", '[package]\nname = "shop"\nversion = "0.1.0"\nedition = "2021"\n'), shop.write(".gitignore", "target\n")
        tests = ("cargo", "test", "-q", "--offline", "--lib")
    else:
        print("  no cargo here: its words are played")
        tests = ("sh", "-c", HELD.replace("FILE", "src/lib.rs"))
    shop.write("src/lib.rs", "pub fn total(prices: &[u32]) -> u32 {\n    prices.iter().sum()\n}\n"), shop.commit()
    shop.write("src/lib.rs", RUST + RUST_TESTS)
    said = shop.expect(1, "stays green without:\n  src/lib.rs:3-5  if sum > 10_000 {\n", words=("--base", "HEAD"), tests=tests)
    assert "mod tests" not in said and "assert" not in said, said
    shop.commit(), shop.write("src/lib.rs", RUST + RUST_TESTS.replace("ten_percent", "ten"))
    shop.expect(2, "no code changed since", words=("--base", "HEAD"), tests=tests)


@shop
def test_the_line_that_names_the_tests(shop):
    """It stays when the code goes, or nothing runs these tests any more."""
    if shutil.which("cargo"):
        shop.write("Cargo.toml", '[package]\nname = "shop"\nversion = "0.1.0"\nedition = "2021"\n'), shop.write(".gitignore", "target\n")
        tests = ("cargo", "test", "-q", "--offline", "--lib")
    else:
        print("  no cargo here: its words are played")
        tests = ("sh", "-c", "grep -q 'pub fn' src/lib.rs || exit 1; grep -q 'mod tests;' src/lib.rs || exit 0; " + HELD.replace("FILE", "src/lib.rs src/tests.rs"))
    old, line = "pub fn total(prices: &[u32]) -> u32 {\n    prices.iter().sum()\n}\n", "\n#[cfg(test)]\nmod tests;\n"
    shop.write("src/lib.rs", old), shop.commit()
    shop.write("src/tests.rs", "".join(row[4:] + "\n" for row in RUST_TESTS.split("\n")[3:-2]))
    for text in (RUST + line, line + RUST):
        shop.write("src/lib.rs", text)
        first = text[:text.index("    if sum")].count("\n") + 1
        shop.expect(1, f"stays green without:\n  src/lib.rs:{first}-{first + 2}  if sum > 10_000 {{\nThe tests are", words=("--base", "HEAD"), tests=tests)
    shop.write("src/lib.rs", old + line)
    shop.expect(2, "no code changed since", words=("--base", "HEAD"), tests=tests)


@shop
def test_the_tests_are_named_once(shop):
    """Whatever goes: with no such line nothing runs the tests, and Rust refuses two."""
    line, inside, code = "#[cfg(test)]\nmod tests;\n", RUST_TESTS.replace("mod tests", "mod inside"), "fn a() -> u32 {\n    %d\n}\n"
    for old, new in ((code % 1, code % 2 + line), (code % 1, line + code % 2), (code % 1 + line, line + code % 2), (line + code % 1, code % 2 + line), (line + code % 1, line + code % 2),
                     (code % 1, code % 2 + inside + line), (code % 1 + line + inside, code % 2 + inside + line), (code % 1 + line.replace("tests", "old_tests"), code % 2 + line),
                     (line + code % 1, "fn b() {}\n" + code % 2 + line)):
        shop.write("src/lib.rs", old), shop.write("notes", old + new), shop.commit(), shop.write("src/lib.rs", new)
        now, before = without.changed(str(shop.root), "HEAD")
        lines, parts = now["src/lib.rs"], without.parts_of(str(shop.root), "HEAD", now, before)
        ways = [before["src/lib.rs"], *(without.taken(part, lines) for one in parts for part in (one, *without.smaller(one, lines)))]
        for way in map("".join, ways):
            assert way.count("mod tests;") == 1 and "old_tests" not in way and way.count("mod inside") == (inside in new), (old, new, way)
        moved = old[0] != new[0]  # Git then shows a function that goes, and a new one.
        assert "    1\n" in ways[0] and (moved or any("    1\n" in way for way in ways[1:])), (old, new, ways)


def test_the_lines_around_the_tests():
    """What is code in a file of Rust, and what each part was before."""
    def lines(text):
        return without.lines_of(text.encode())
    for line, start, end in (("#[cfg(test)]\nmod tests;\n", 1, 3), ('#[cfg(test)]\n#[path = "cart_tests.rs"]\nmod slow;\n', 1, 4), ("#[cfg(test)] pub(crate) mod test_cart;\n", 1, 2), ("#[cfg(test)]\nmod helpers;\n", 0, 0), ('#[cfg(test)]\n// ] #[path = "tests.rs"]\nmod helpers;\n', 0, 0),
                             ('#[cfg(test)]\n#[cfg_attr(windows, path = "tests.rs")]\nmod helpers;\n', 0, 0), ('#[cfg(test)] #[path = "helpers.rs"] mod tests;\n', 0, 0),
                             ('#[cfg(test)]\n#[allow(unused)] #[path = r"a//tests.rs"]\nmod slow;\n', 1, 4), ("mod tests;\n", 0, 0), ("// #[cfg(test)] mod tests;\n", 0, 0)):
        text = lines("fn a() {}\n" + line + "fn b() {}\n")
        assert without.named("src/cart.rs", text) == [(start, end)] * (end > 0) and without.named("cart.py", text) == [], line
        assert without.bare("src/cart.rs", text) == [row for index, row in enumerate(text) if not start <= index < end], line


@shop
def test_a_new_file_with_its_own_tests(shop):
    """They go with it, so a green run without the change does not say that they prove nothing."""
    held = "! test -f src/cart.rs || { " + HELD.replace("FILE", "src/cart.rs src/cart/tests.rs")
    shop.write("src/cart/tests.rs", RUST_TESTS)
    for own in ("#[cfg(test)]\nmod tests;\n", RUST_TESTS):
        shop.write("src/cart.rs", RUST + own)
        said = shop.expect(1, "stays green without:\n  src/cart.rs:3-5  if sum > 10_000 {\n", tests=("sh", "-c", held + "; }"))
        assert "proves nothing" not in said, said
    shop.expect(0, "}` fails without any part of it that was tried: a test holds each one.", tests=("sh", "-c", held + " && grep -q 500 src/cart.rs; }"))
    shop.write("src/cart.rs", RUST_TESTS)
    shop.expect(0, "Its own tests go with this change.\n2 runs", tests=("true",))


@shop
def test_a_program_of_rust(shop):
    """Its test holds the path of the program: in a copy, the one of the copy, even if the checkout was built before."""
    if not shutil.which("cargo"):
        print("  no cargo here: no program is built")
        return
    shop.write("Cargo.toml", '[package]\nname = "cart"\nversion = "0.1.0"\nedition = "2021"\n'), shop.write(".gitignore", "target\n")
    shop.write("src/main.rs", 'fn main() {}\n'), shop.commit()
    shop.write("src/main.rs", 'fn main() {\n    println!("cart 1");\n}\n')
    shop.write("tests/cli.rs", '#[test]\nfn says() {\n    let done = std::process::Command::new(env!("CARGO_BIN_EXE_cart")).output().unwrap();\n    assert_eq!(done.stdout, b"cart 1\\n");\n}\n')
    subprocess.run(["cargo", "test", "-q", "--offline"], cwd=shop.root, check=True, capture_output=True)
    shop.expect(0, "fails without this change", words=("--base", "HEAD"), tests=("cargo", "test", "-q", "--offline"))


@shop
def test_the_files_of_cargo(shop):
    """In a copy, each file of Rust is new, and the builds go in the copy."""
    outside = shop.root.parent / "outside.rs"
    outside.write_text(""), shop.write("src/lib.rs", ""), shop.write("target/a.rs", ""), shop.write(".gitignore", "target\n"), shop.write("gone.rs", ""), shop.commit()
    (shop.root / "link.rs").symlink_to(outside), (shop.root / "gone.rs").unlink()
    for path in (outside, shop.root / "src/lib.rs", shop.root / "target/a.rs"):
        os.utime(path, (1, 1))
    start, names = time.time() - 2, ("CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR", "CARGO_BUILD_BUILD_DIR")
    kept = {name: os.environ.pop(name) for name in names if name in os.environ}

    def builds(name):
        shutil.rmtree(shop.tmp / "copy", ignore_errors=True)
        copy = without.Copy(str(shop.root), ["true"], str(shop.root), str(shop.tmp / "copy"))
        return copy, (copy.env.get(name) or "").replace(str(copy.home), "HOME")

    try:
        for name in names:
            for asked, inside in {"target": "target", str(shop.root / "target"): "HOME/tree/my shop/target", "../shared": f"HOME/{name}", "/nowhere/shared": f"HOME/{name}"}.items():
                os.environ[name] = asked
                assert builds(name)[1] == inside, (name, asked)
            del os.environ[name]
            assert not builds(name)[1], name
        copy = builds(name)[0]
        assert (copy.tree / "src/lib.rs").stat().st_mtime > start
        assert (copy.tree / "target/a.rs").stat().st_mtime == outside.stat().st_mtime == (shop.root / "src/lib.rs").stat().st_mtime == 1
        (shop.root / "target").rename(shop.tmp / "builds"), (shop.root / "target").symlink_to(shop.tmp / "builds")
        assert builds("CARGO_TARGET_DIR")[1] == "HOME/CARGO_TARGET_DIR", "a link out of the checkout"
    finally:
        for name in names:
            os.environ.pop(name, None)
        os.environ.update(kept)


@shop
def test_what_no_test_would_miss(shop):
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    said = shop.expect(1, "stays green without:\n  src/cart.py:10-11  if coupon and coupon[\"old\"]:\n  src/cart.py:15  return round(sum(prices), 2)\nThe tests are too weak for this change", "\n11 runs, ")  # The file is broken once, not for each part.
    assert said.count("src/cart.py") == 2, ("no comment, no import, no log and no words of a text", said)
    shop.commit()
    shop.expect(1, "src/cart.py:10-11")
    shop.expect(2, "no code changed since", words=("--base", "HEAD"))
    shop.expect(2, "no commit to compare with", words=("--base", "nothing"))


@shop
def test_notes_under_the_diff(shop):
    """The step of the action, in a checkout of one commit, as GitHub makes it: no branch to compare with, and no parent.
    The main branch took a line away from one file and added three, above the change: the page shows the lines of the branch."""
    rates = [f"RATE{number} = {number}\n" for number in range(12)]
    shop.git("switch", "-q", "main"), shop.write("src/foot.py", "".join(rates)), shop.commit(), shop.git("switch", "-q", "-C", "coupon")
    shop.write("src/foot.py", "".join(rates[:11]) + "RATE11 = 110\n")
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK), shop.write("src/a, 100%.py", "RATE = 1\n")
    for index in range(20):
        shop.write(f"src/page{index}.py", "\nHEAD = 1\n")
    shop.commit(), shop.git("switch", "-q", "main"), shop.write("src/foot.py", "".join([rates[0], *rates[2:5], "\n" * 3, *rates[5:]])), shop.commit(), shop.git("merge", "-q", "--no-ff", "-m", "merge", "coupon")
    clone, summary = shop.root.parent / "clone", shop.root.parent / "summary"
    shop.git("clone", "-q", "--depth", "1", f"file://{shop.root}", str(clone))
    head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    step = textwrap.dedent((ROOT / "action.yml").read_text().split("run: |\n")[1])
    env = {**os.environ, "TMPDIR": str(shop.tmp), "GITHUB_ACTION_PATH": str(ROOT), "GITHUB_BASE_REF": "release", "GITHUB_STEP_SUMMARY": str(summary), "MINUTES": MINUTES}
    for tests, sha, why in (("python3 -S test_cart.py\n", head, None), ("false | true", head, "`false | true` does not pass in a copy"), ("true", "another", "no commit to compare with")):
        done = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", step], cwd=clone, env={**env, "TESTS": tests, "GITHUB_SHA": sha}, capture_output=True, text=True, timeout=SECONDS_MAX)
        said = done.stdout + done.stderr
        assert done.returncode == 0, said
        notes = [line for line in said.splitlines() if line.startswith("::")]
        if why:
            assert len(notes) == 1 and notes[0].startswith(f"::warning title=No answer from reflexe without::{why}"), said
            assert f"    reflexe without: {why}" in summary.read_text(), said
            continue
        title = "title=No test would miss this::`python3 -S test_cart.py`"
        assert notes[0] == f"::notice file=src/cart.py,line=10,endLine=11,{title} stays green without this.", said
        assert notes[2].startswith(f"::notice file=src/a%2C 100%25.py,line=1,endLine=1,{title} passes with this file broken too."), said
        assert "file=src/foot.py,line=12,endLine=12," in notes[3], said
        assert len(notes) == 10 and notes[-1].endswith(" 14 more in the summary of the run."), said
        assert "src/page9.py" in summary.read_text() and " more\n" not in summary.read_text(), "the whole list"
        assert "    `python3 -S test_cart.py` stays green without:\n      src/cart.py:10-11  if coupon" in summary.read_text() and "::" not in summary.read_text(), summary.read_text()
    shop.expect(1, "comes first:\n  src/a, 100%.py\n", "\n  and 2 more\n", words=("--base", "HEAD^1"), tests=("python3", "-S", "test_cart.py"))
    said = shop.expect(1, "It proves nothing", words=("--base", "HEAD^1", "--notes", "HEAD^2"), tests=("grep", "-q", "cart", "test_cart.py"))
    assert "::notice file=src/a%2C 100%25.py,line=1,endLine=1,title=No test would miss this::`grep -q cart test_cart.py` passes without any of this change too." in said and said.count("any of this change too. Fine") == 1, said


@shop
def test_a_test_holds_each_part(shop):
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + STRONG)
    shop.expect(0, "a test holds each one", "\n11 runs, ")  # None for what is not code any more.


@shop
def test_a_file_that_the_tests_never_open(shop):
    """One line for the file, one run more, and nothing else is tried in it. Better assertions would change nothing."""
    page = "def page(words):\n    return words.upper()\n\n\n"
    shop.write("src/page.py", page + "def foot():\n    return 1\n"), shop.commit(), shop.git("branch", "-f", "main")
    shop.write("src/page.py", page.replace("upper", "lower") + "HEAD = 1\n\n\ndef foot():\n    return 2\n")
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + STRONG)
    said = shop.expect(1, "`python3 -S test_cart.py` passes with these files broken too. It does not need them, or a build comes first:\n  src/page.py\n13 runs, ", words=("--copies", "1"),
                       tests=("python3", "-S", "test_cart.py"))
    assert "stays green without" not in said and "a test holds" not in said, said
    shop.write("test_cart.py", HEAD + WEAK)
    shop.expect(1, "stays green without:\n  src/cart.py:10-11", "The tests are too weak", "comes first:\n  src/page.py\n")
    shop.write("test_cart.py", "import os\nassert os.path.exists('src/cart.py')\n")
    shop.expect(1, "It proves nothing about it.\n", "comes first:\n  src/cart.py\n  src/page.py\n5 runs, ")


@shop
def test_a_test_that_proves_nothing(shop):
    """The new file goes and the old one comes back, before the tests of the change run."""
    shop.git("rm", "-q", "src/cart.py")
    shop.write("src/basket.py", AFTER), shop.write("test_cart.py", "import os\nassert os.path.exists('src/cart.py') != os.path.exists('src/basket.py')\n")
    shop.expect(1, "passes without any of this change", "It proves nothing about it.")


@shop
def test_another_folder(shop):
    """A command that does not test the copy says nothing of the change: it was "proves nothing"."""
    shop.write(".gitignore", "where\nbuild\n"), shop.write("where", f"{shop.root}\n"), shop.write("build/check.py", "import sys\n")
    shop.write("check", "#!/bin/sh\nexit 0\n"), (shop.root / "check").chmod(0o755), shop.commit(), shop.git("branch", "-f", "main")
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    for tests in (("sh", "-c", 'cd "$(cat where)" && python3 -S test_cart.py'), (sys.executable, "-S", "build/check.py"), ("true",)):
        shop.expect(2, "passes with all the code broken too, tests included. It does not test a copy of this checkout: ", tests=tests)
    shop.expect(1, "It proves nothing about it.\n", "comes first:\n  src/cart.py\n", tests=("./check",))
    slow = "grep -q import test_cart.py || sleep 30"  # Two runs in time, and not the third one.
    shop.expect(2, "no time was left to see if it tests the copy: --minutes", words=("--minutes", "0.05", "--copies", "1"), tests=("sh", "-c", slow))


@shop
def test_rights_and_programs(shop):
    """A program stays one when it comes back, a file that nobody may write is written, and a folder that nobody may read is said."""
    shop.write("tool", "#!/bin/sh\necho old\n"), (shop.root / "tool").chmod(0o755), shop.write("vendor/a.txt", "a\n"), shop.commit()
    (shop.root / "tool").unlink(), shop.write("new", "#!/bin/sh\necho new\n"), (shop.root / "new").chmod(0o755)
    shop.write("src/cart.py", AFTER), (shop.root / "src/cart.py").chmod(0o444), (shop.root / "vendor").chmod(0o555), (shop.root / "locked").mkdir(0)
    try:
        shop.expect(1, "the copy is not whole: ", "locked", "broken too", "  src/cart.py\n", tests=("sh", "-c", 'test "$(./new)" = new'))
        shop.expect(1, "proves nothing", words=("--base", "HEAD"), tests=("sh", "-c", 'test "$(./new || ./tool)"'))
    finally:
        (shop.root / "vendor").chmod(0o755), (shop.root / "locked").chmod(0o755)


@shop
def test_what_changes_nothing(shop):
    """No run for a type, a text, a version, a name for the log or a new layout. A field of a class is code."""
    typed = BEFORE.replace("prices)", "prices: list) -> float", 1).replace("    return", "    words: str = 'a'\n    return")
    shop.write("src/cart.py", BEFORE.replace("    return", "    words = 'a'\n    return")), shop.write("page.js", "f(a, b)\n"), shop.commit()
    shop.write("src/cart.py", '"""A cart."""\n__version__ = "2"\nlogger = print\n' + typed), shop.write("page.js", "f(\n  a,\n  b)\n")
    # A version is not a part. The tests open cart.py, and page.js is new.
    shop.expect(1, "passes without any of this change too. It proves nothing about it.\n", "comes first:\n  page.js\n5 runs, ")
    shop.write("src/cart.py", typed)
    shop.expect(2, "tests, comments, types and styles apart", words=("--base", "HEAD"))
    shop.write("src/cart.py", typed + "class Coupon:\n    old: bool\n")
    shop.write("test_cart.py", HEAD + "import cart\nassert cart.Coupon\n")
    shop.expect(1, "src/cart.py:5  old: bool", words=("--base", "HEAD"))


@shop
def test_types_are_no_parts(shop):
    """A field of a type is not tried: alone, beside code that a test holds, or at the head of a block that can go."""
    start = "interface Shop {\n  name: string\n}\nlet a = 1\ninterface Cart {\n  prices: number[]\n}\n"
    shop.write("src/cart.ts", start), shop.commit()
    shop.write("src/cart.ts", start.replace("string\n", "string\n  town?: string\n").replace("[]\n", "[]\n  coupon?: string\n}\nfunction pay(cart: Cart) {\n  return cart.coupon\n"))
    held = ("sh", "-c", "grep -q 'function pay' src/cart.ts")
    said = shop.expect(1, "stays green without:\n  src/cart.ts:11  return cart.coupon\nThe tests", words=("--base", "HEAD"), tests=held)
    assert "\n6 runs, " in said, said
    shop.write("src/b.ts", "let b = 1\n")
    shop.expect(1, "  src/cart.ts:8-11  function pay(cart: Cart) {\n", words=("--base", "HEAD"), tests=("sh", "-c", "grep -q prices src/cart.ts && test -f src/b.ts"))


@shop
def test_a_block_and_a_line_inside(shop):
    """Both can go: the longer one is named."""
    shop.write("src/cart.py", BEFORE + "if prices:\n    start(1)\n"), shop.commit()
    shop.write("src/cart.py", BEFORE + "def main():\n    start(2)\n    return 1\n")
    shop.expect(1, "src/cart.py:3-5  def main():", words=("--base", "HEAD"))


@shop
def test_lines_that_only_go_away(shop):
    shop.write("src/cart.py", BEFORE.replace("    return", "    prices = prices[1:]\n    return")), shop.commit()
    shop.write("src/cart.py", BEFORE), shop.write("test_cart.py", HEAD + "assert total([1, 2]) == 3\n")
    shop.expect(0, "fails without this change.\n2 runs", words=("--base", "HEAD"))


@shop
def test_what_cannot_be_told(shop):
    shop.expect(2, "no code changed since")
    shop.write("README.md", "A bigger shop.\n"), shop.write("test_cart.py", HEAD + "assert total([]) == 0\n")
    shop.expect(2, "no code changed since")
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + "sys.exit('it is broken')\n")
    shop.expect(2, "does not pass in a copy of this checkout", "it is broken")
    shop.expect(2, "did not end in 0.01 minutes", words=("--minutes", "0.01"), tests=("sleep", "30"))
    shop.expect(2, "does not pass", "pytets: ", "not found", tests=("pytets",))
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD)
    shop.expect(2, "did not end in 0.05 minutes", words=("--minutes", "0.05"), tests=("sh", "-c", "grep -q coupon=None src/cart.py || sleep 30"))
    shop.expect(2, "in no Git repository", folder=shop.root.parent)
    shop.expect(2, "which tests?", tests=())


@shop
def test_a_full_path_in_the_command(shop):
    """It becomes the one of the copy, whatever comes after it. A folder beside the checkout keeps its own."""
    shop.write("src/cart.py", "A = 1\n"), shop.commit()
    shop.write("src/cart.py", "A = 1\nB = 2\n")
    beside = Path(f"{shop.root}-old")
    beside.mkdir()
    back = str(shop.root).replace(" ", "\\ ")
    for command in (f"cd '{shop.root}' && grep -q B src/cart.py", f"cd {back} && grep -q B src/cart.py", f"cd '{beside}' && cd '{shop.root}/src' && grep -q B cart.py"):
        shop.expect(0, "a test holds each one", words=("--base", "HEAD"), tests=("sh", "-c", command))
    link = shop.root.parent / "link"
    link.symlink_to(shop.root)
    shop.write(".gitignore", ".venv\n"), shop.write(".venv/pyvenv.cfg", "home = /usr/bin\n"), shop.write(".venv/bin/check", f"#!/bin/sh\ngrep -q B '{link}/src/cart.py'\n")
    (shop.root / ".venv/bin/check").chmod(0o755)
    for folder, tests in ((link, ("grep", "-q", "B", f"{link}/src/cart.py")), (link / "src", ("grep", "-q", "B", f"{link}/src/cart.py")),
                          (link, ("sh", "-c", 'grep -q B "$CART"')), (link, (".venv/bin/check",))):
        with patch.dict(os.environ, PWD=str(folder), CART=f"{link}/src/cart.py"):
            shop.expect(0, "a test holds each one", words=("--base", "HEAD"), tests=tests, folder=folder)
    here = os.getcwd()
    os.chdir(shop.root)
    try:
        with patch.dict(os.environ, PWD="."):
            assert without.Copy(str(shop.root), ["./a"], str(shop.root), str(shop.tmp / "copy")).command == ["./a"], "a name that is not a full path moves nothing"
    finally:
        os.chdir(here)


@shop
def test_a_virtual_environment(shop):
    """Its programs start with the path of the checkout: in the copy, they must read the code of the copy."""
    tool = shop.root / ".venv/bin/check"
    shop.write(".gitignore", ".venv\n"), shop.write(".venv/pyvenv.cfg", "home = /usr/bin\n")
    shop.write(".venv/bin/check", f"#!/bin/sh\ngrep -q coupon '{shop.root}/src/cart.py'\n"), tool.chmod(0o755)
    shop.write("tools/own", f"cd '{shop.root}'\n"), (shop.root / ".venv/bin/own").symlink_to(shop.root / "tools/own")  # Through this link, a copy would write here.
    shop.write("src/cart.py", AFTER)
    shop.expect(1, "src/cart.py", tests=(str(tool),))
    assert "proves nothing" not in shop.expect(1, "stays green without", tests=(".venv/bin/check",))


@shop
def test_the_folder_of_cmake(shop):
    """It holds the path of the checkout: generated again, it builds the copy. If that fails, nothing is built."""
    shop.write(".gitignore", "build\nbin\n"), shop.write("CMakeLists.txt", ""), shop.write("src/cart.cpp", ""), shop.commit()
    for name, home in (("build", shop.root), ("build/_deps/zlib", f"{shop.root}/build/_deps"), ("build/old", "/nowhere")):
        shop.write(f"{name}/CMakeCache.txt", f"HOME={home}\n")
    shop.write("bin/cmake", f"#!/bin/sh\necho \"$1\" >> '{shop.root.parent}/asked'\nhome=$(sed s/^HOME=// \"$1/CMakeCache.txt\")\necho \"grep -q A '$home/src/cart.cpp' && grep -q B '$home/src/cart.cpp'\" > \"$1/Makefile\"\n")
    (shop.root / "bin/cmake").chmod(0o755), shop.write("build/Makefile", f"touch '{shop.root.parent}/person'\n"), shop.write("src/cart.cpp", "int A;\nint B;\n")
    with patch.dict(os.environ, PATH=f"{shop.root}/bin:{os.environ['PATH']}"):
        shop.expect(0, "a test holds each one", words=("--copies", "1"), tests=("sh", "build/Makefile"))
        assert (shop.root.parent / "asked").read_text().count("\n") == 1, "a cache inside another one is generated with it"
        outside = shop.root.parent / "outside"
        outside.write_text(f"HOME={shop.root}\n"), (shop.root / "build/linked").mkdir(), (shop.root / "build/linked/CMakeCache.txt").symlink_to(outside)
        for broken in ("#!/no/such/program\n", "#!/bin/sh\nexit 1\n"):
            shop.write("bin/cmake", broken), (shop.root / "bin/cmake").chmod(0o755)
            for tests in (("sh", "build/Makefile"), ("test", "-d", "build")):
                shop.expect(2, "does not pass in a copy", tests=tests)
        assert outside.read_text() == f"HOME={shop.root}\n", "a cache behind a link is not ours to touch"
        shop.write("CMakeCache.txt", f"HOME={shop.root}\n"), shop.write("Makefile", "")
        shop.expect(2, "passes with all the code broken too", words=("--base", "HEAD"), tests=("sh", "-c", "test -e src/cart.cpp && test ! -e Makefile"))  # The code is there too: it stays.
    assert not (shop.root.parent / "person").exists()
    shop.write("CMakeFiles/4/id.c", "int a;\n"), shop.write("other/CMakeCache.txt", ""), shop.write("other/id.c", "int a;\n"), shop.write("src/new.c", "int a;\n")
    assert sorted(without.changed(str(shop.root), "HEAD")[0]) == ["src/cart.cpp", "src/new.c"], "what CMake writes is not a part of the change"


@shop
def test_a_build_of_cmake(shop):
    """Two builds in a row, often in the same second: the program is linked again each time."""
    if not shutil.which("cmake"):
        print("  no cmake here: no program is built")
        return
    shop.write("src/cart.cpp", "int total(int price, bool half) {\n    return price;\n}\n")
    shop.write("CMakeLists.txt", "cmake_minimum_required(VERSION 3.20)\nproject(shop CXX)\nadd_library(shop src/cart.cpp)\nadd_executable(check check.cpp)\ntarget_link_libraries(check shop)\nenable_testing()\nadd_test(NAME check COMMAND check)\n")
    shop.write("check.cpp", "int total(int, bool);\nint main() { return total(4, true) != 2; }\n"), shop.commit()
    shop.write("src/cart.cpp", "int total(int price, bool half) {\n    int most = 90;\n    if (half) {\n        price /= 2;\n    }\n    if (price > most) {\n        price = most;\n    }\n    return price;\n}\n")
    tests = ("sh", "-c", "cmake --build build && cd build && ctest")
    subprocess.run(["cmake", "-S", ".", "-B", "build"], cwd=shop.root, check=True, capture_output=True)
    said = shop.expect(1, "stays green without:\n  src/cart.cpp:6-8  if (price > most) {\n", "No test was asked for 1 part", words=("--base", "HEAD"), tests=tests)
    assert not list(shop.root.glob("build/check")), "nothing is built in the checkout"
    assert "CMakeFiles" not in said, "what CMake writes is not a part of the change"


def test_the_date_of_a_file():
    """Cargo keeps a build that is newer than the file, and both can be of the same second."""
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        shop = Shop(folder)
        copy = without.Copy(str(shop.root), ["true"], str(shop.root), str(shop.tmp))
        dates = [time.time()]
        for _ in range(3):
            copy.write("src/cart.py", ["a\n"])
            dates.append((copy.tree / "src/cart.py").stat().st_mtime)
        assert dates == sorted(set(dates)), dates


def test_a_run_that_never_ends():
    with tempfile.TemporaryDirectory(prefix="reflexe-test-") as folder:
        shop = Shop(folder)
        copy = without.Copy(str(shop.root), ["sh", "-c", "sleep 30 & echo $! >child; wait"], str(shop.root), str(shop.tmp))
        assert without.Copy(str(shop.root), ["no-such-program"], str(shop.root), str(shop.tmp / "late")).run(0) is None, "nothing starts once the time is over"
        start = time.monotonic()
        assert copy.run(0.5) is None and time.monotonic() - start < 10
        assert gone((copy.tree / "child").read_text().strip()), "its children go with it"
        part = without.Part("src/cart.py", 0, 2, ())
        assert without.search(None, [copy], {"src/cart.py": ["a\n", "b\n"]}, [part], 0, 1, print) == ([], [], [part], 0, 0), "what was not tried is counted"


@shop
def test_nothing_is_left_running(shop):
    """A process that the tests started in its own session goes with the copy. One that works in the checkout stays."""
    shop.write("src/cart.py", AFTER)
    pids, sleep = shop.root.parent / "pids", "import time; time.sleep(300)"
    shop.write("test_cart.py", HEAD + f"""import os, subprocess
child = subprocess.Popen([sys.executable, "-c", {sleep!r}, os.getcwd()], start_new_session=True)
open({str(pids)!r}, "a").write(f"{{child.pid}}\\n")
""")
    mine = subprocess.Popen([sys.executable, "-c", sleep, str(shop.root)], cwd=shop.root)
    try:
        shop.expect(1, "proves nothing")
        left = pids.read_text().split()
        assert len(left) > 1 and all(gone(pid) for pid in left) and mine.poll() is None, left
    finally:
        mine.kill(), mine.wait()


@shop
def test_several_copies(shop):
    """The same answer with one copy or four, and with tests that fail in each copy but the first."""
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    places = shop.root.parent / "places"
    names = lambda text: [line for line in text.splitlines() if line.startswith("  ")]
    alone = "case $PWD in */reflexe-without-*/[1-9]/*) exit 1 ;; esac; "
    for first, used in (("", 4), (alone, 1)):
        script = f"{first}echo \"$PWD|$TMPDIR\" >>'{places}'; exec '{sys.executable}' test_cart.py"
        found = {}
        for asked, count in (("1", 1), ("9", used)):
            found[asked] = names(shop.expect(1, "stays green without", words=("--copies", asked), tests=("sh", "-c", script)))
            seen = [line.split("|") for line in places.read_text().splitlines()]
            assert [len(set(column)) for column in zip(*seen)] == [count, count], seen
            places.unlink()
        assert found["1"] and found["1"] == found["9"]
    slow = f"pwd >>'{places}'; grep -q coupon=None src/cart.py || exit 1; sleep 4"
    shop.expect(1, "Not tried, for lack of time: ", words=("--minutes", "0.2", "--copies", "4"), tests=("sh", "-c", slow))
    assert len(set(places.read_text().splitlines())) == 1, "a slow suite has no time to lose"


@shop
def test_the_copy(shop):
    """The same as with `cp`, whatever the way: links, rights, dates, a folder that nobody may write in, a file that is none."""
    place = shop.root / "node_modules"
    for name in ("a/b/c/d/e.js", "a/.hidden", "odd \u00e9 \n name", "run"):
        shop.write(f"node_modules/{name}", name)
    (place / "empty/one").mkdir(parents=True), (place / "run").chmod(0o755), os.mkfifo(place / "a/pipe")
    (place / "link").symlink_to("a/b"), (place / "nowhere").symlink_to("not/there"), os.utime(place / "a/b/c/d/e.js", (1, 1)), os.utime(place / "a/b", (2, 2))
    (place / "a/b/c").chmod(0o555)

    def undated(path, root):  # A Mac gives a new date to the folders below the third level.
        return path.is_symlink() or sys.platform == "darwin" and path.is_dir() and len(path.relative_to(root).parts) > 3

    def tree(root):
        paths = sorted(root.rglob("*"))
        return [(str(path.relative_to(root)), (at := path.lstat()).st_mode, undated(path, root) or int(at.st_mtime), os.readlink(path) if path.is_symlink() else path.is_file() and path.read_bytes()) for path in paths]
    try:
        assert without.copied(str(shop.root), str(shop.tmp / "one")) == [] and len(tree(shop.root)) > 40
        assert tree(shop.tmp / "one") == tree(shop.root)
        (shop.tmp / "one/node_modules/run").write_text("changed")
        assert (place / "run").read_text() == "run", "a copy, not the same file"
    finally:
        for root in (shop.root, shop.tmp / "one"):
            (root / "node_modules/a/b/c").chmod(0o755)


@shop
def test_a_large_checkout(shop):
    """What the copies cost is in the time that was asked for. An invented clock: a real one says little on a busy machine."""
    shop.write("src/cart.py", AFTER + "".join(f"A{number} = {number}\n" for number in range(95)))  # More than the time allows.
    clock, made, now, real = [0.0], [], SimpleNamespace(), (without.Copy, without.time, without.shutil, without.AWAY)

    class Slow(without.Copy):
        def __init__(self, *words):
            super().__init__(*words)
            clock[0] += now.cost
            made.append(self)

        def run(self, seconds):
            clock[0] += max(0, min(seconds, now.suite))
            (self.home / "output").touch()
            return None if seconds < now.suite else "coupon=None" in (self.tree / "src/cart.py").read_text()

    def rmtree(path, **words):
        clock[0] += without.AWAY * now.cost * len(made)
        real[2].rmtree(path, **words)
    without.Copy, without.time = Slow, SimpleNamespace(monotonic=lambda: clock[0], time=time.time)
    without.shutil = SimpleNamespace(**{**vars(real[2]), "rmtree": rmtree})
    cases = (0, 1, 4, 4, 4), (2, 1, 4, 3, 4), (3, 1, 4, 2, 3), (20, 1, 4, 1, 1), (20, 25, 1, 1, 1), (40, 25, 1, 1, 1), (60, 25, 1, 1, 1)
    try:
        for now.cost, now.suite, most, *counts in cases:
            for without.AWAY, count in zip((2, 1), counts):  # A Mac, then the others.
                clock[0], made[:] = 0.0, []
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
                    without.without(str(shop.root), ["true"], None, 1.5, most, "HEAD")  # As in GitHub Actions, where a Mac waits for the cleaning too.
                late, named = "did not end in" in said.getvalue(), f"in 1.5 minutes, {now.cost} s of them to copy this checkout: " in said.getvalue()
                assert (late or now.cost < 40) and late == named, (now, without.AWAY, said.getvalue())
                assert len(made) == count, (now, without.AWAY, len(made))
                # Runs at the same time are counted one after the other here: the last ones can pass the end.
                assert clock[0] <= max(90, (1 + without.AWAY) * now.cost) + (count - 1) * now.suite, (now, without.AWAY, clock[0])
        clock[0], now.cost, now.suite = 0.0, 40, 20
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as said:
            without.without(str(shop.root), ["true"], None, 1.5, 1)
        assert ("did not end in" in said.getvalue()) == (sys.platform != "darwin"), "a Mac has more time for the tests when nobody waits for the cleaning"
    finally:
        without.Copy, without.time, without.shutil, without.AWAY = real


@shop
def test_the_name_of_the_folder(shop):
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    for name in ("output", "t"):
        shop.root = shop.root.rename(shop.root.parent / name)
        shop.expect(1, "stays green without", words=("--copies", "2"))


@shop
def test_cut_in_the_middle(shop):
    """The time is over during a run, or the agent stops the command."""
    shop.write("src/cart.py", AFTER)
    slow = "grep -q coupon=None src/cart.py && { grep -q round src/cart.py || %s; }"
    cuts = slow.replace("grep -q round src/cart.py", f"test $(wc -l <src/cart.py) -eq {AFTER.count(chr(10))}")
    late = "Not tried, for lack of time: "
    shop.expect(1, "src/cart.py:10-", late, words=("--minutes", "0.05", "--copies", "1"), tests=("sh", "-c", slow % "sleep 30"))
    shop.expect(2, "that was tried.\n" + late + "5.", words=("--minutes", "0.05", "--copies", "1"), tests=("sh", "-c", cuts % "sleep 30"))
    shop.write("src/cart.py", BEFORE + "A = 1\nB = 2\nC = 3\n")  # Two runs that do not end, one after the other or both at once.
    last = "grep -q A src/cart.py && { grep -q B src/cart.py && grep -q C src/cart.py || sleep 30; }"
    for copies in ("1", "4"):
        shop.expect(2, late + "2.", words=("--minutes", "0.05", "--copies", copies), tests=("sh", "-c", last))
    shop.write("src/cart.py", AFTER)
    pids = shop.root.parent / "pids"
    wait = f"{{ echo $$ >>'{pids}'; exec sleep 30; }}"
    # A busy machine gives the process back late: the stop comes when the tests are there, and `without` does not know them yet.
    busy = """import runpy, subprocess, sys, time
def start(*words, real=subprocess.Popen, **named):
    process = real(*words, **named)
    time.sleep(0.5 if named.get("start_new_session") else 0)
    return process
subprocess.Popen, sys.argv, sys.path[0] = start, sys.argv[1:], sys.argv[1].rpartition("/")[0]
runpy.run_path(sys.argv[0], run_name="__main__")"""
    blind = f"grep -q def src/cart.py || {wait}"
    first = [f"mkdir '{shop.root.parent / name}'" for name in ("whole", "part")]
    alone = f"if grep -q coupon=None src/cart.py; then {first[0]}; else {first[1]} && exit 1; {wait}; fi"  # Red side by side, then the first copy by itself.

    def often(process):  # Claude Code sends it twice. The second one comes during the clean-up.
        for _ in range(1000):
            if process.poll() is not None:
                break
            process.terminate()
            time.sleep(0.005)
    once, hard = subprocess.Popen.terminate, subprocess.Popen.kill  # Codex gives no signal to hear.
    # During the first run, then with several copies at work.
    for script, count, start, stop in ((wait, 1, (), once), (cuts % wait, 2, (), once), (cuts % wait, 2, (), often), (wait, 1, (), hard), (cuts % wait, 2, (), hard),
                                       *((script, count, ("-c", busy), stop) for script, count, stop in ((wait, 1, once), (wait, 1, hard), (cuts % wait, 2, once), (cuts % wait, 2, hard), (blind, 1, once), (alone, 1, once)))):
        pids.write_text("")
        running = subprocess.Popen([sys.executable, *start, str(ROOT / "past/without.py"), "--copies", "4", "--", "sh", "-c", script], cwd=shop.root, env={**os.environ, "TMPDIR": str(shop.tmp)})
        for _ in range(100):
            if len(pids.read_text().splitlines()) >= count:
                break
            time.sleep(0.1)
        stop(running)
        # Ten seconds are too many: a run ends by itself then.
        assert running.wait(5) == (-9 if stop is hard else 143)
        for _ in range(200 if stop is hard else 0):  # Another process tidies up.
            if not list(shop.tmp.iterdir()):
                break
            time.sleep(0.1)
        assert emptied(shop.tmp), "nothing stays behind"
        found = pids.read_text().splitlines()
        assert len(found) >= count and all(map(gone, found)), found


@shop
def test_the_answer_comes_first(shop):
    """To throw the copies away takes long: nobody waits for it on a Mac, a job of GitHub does."""
    tools = shop.root.parent / "tools"
    tools.mkdir(), (tools / "rm").write_text("#!/bin/sh\nsleep 3\nexec /bin/rm \"$@\"\n"), (tools / "rm").chmod(0o755)
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    for words, stays in (((), sys.platform == "darwin"), (("--notes", "HEAD"), False)):
        done = subprocess.run([str(ROOT / "bin/reflexe"), "without", "--minutes", MINUTES, *words, "--", sys.executable, "-S", "test_cart.py"], cwd=shop.root, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, env={**os.environ, "TMPDIR": str(shop.tmp), "PATH": f"{tools}:{os.environ['PATH']}"})  # It ends when nobody can write to this pipe any more.
        assert bool(list(shop.tmp.iterdir())) == stays and "stays green without" in done.stdout, (words, done)
        assert emptied(shop.tmp), "the copies go away"


@shop
def test_the_first_failure_is_enough(shop):
    """The option goes to pytest, and to no other program."""
    for words, asked in (("pytest tests", "pytest -x tests"), (".venv/bin/pytest", ".venv/bin/pytest -x"), ("python3 -m pytest -q", "python3 -m pytest -x -q"), ("uvx pytest", "uvx pytest -x"),
                         ("uv run pytest -k run", "uv run pytest -x -k run"), ("timeout 9 /opt/bin/uv run py.test", "timeout 9 /opt/bin/uv run py.test -x"), ("pytest -m pytest", "pytest -x -m pytest"), ("/opt/python3.11 -I -m pytest", "/opt/python3.11 -I -m pytest -x"), ("coverage run -m pytest", "coverage run -m pytest -x"),
                         *((same, same) for same in ("make pytest", "npm run pytest", "tox -e pytest", "docker compose run pytest", "uv run --with pytest run.py", "python3 pytest_all.py", "pytests", "echo -m pytest", "python3 run.py -m pytest", "uv run --frozen pytest"))):
        assert without.until_a_failure(words.split()) == asked.split(), (words, without.until_a_failure(words.split()))
    fake = shop.root.parent / "pytest"
    fake.write_text(f"#!/bin/sh\n[ \"$1\" = -x ] && shift && exec '{sys.executable}' -S \"$@\"\n"), fake.chmod(0o755)
    shop.write("src/cart.py", AFTER), shop.write("test_cart.py", HEAD + WEAK)
    # With its space: the folder of this test has a random name, and reflexe-test-x... holds the option too.
    assert " -x" not in shop.expect(1, f"`{fake} test_cart.py` stays green without", tests=(str(fake), "test_cart.py")), "the command is shown as it was typed"


def test_statements():
    def cut(text, name="cart.ts"):
        lines = without.lines_of(text.encode())
        return [(start + 1, end) for start, end in without.statements(name, lines, 0, len(lines))]
    assert cut("if a:\n    b\nelse:\n    c\n\nd\n") == [(1, 4), (6, 6)]
    assert cut("function f() {\n  a();\n}\n\nf();\n") == [(1, 3), (5, 5)]
    assert cut("if a; then\n  b\nfi\nc\n") == [(1, 3), (4, 4)]
    assert cut('x = """\nwords\n  more\n"""\ny\n') == [(1, 4), (5, 5)]
    assert cut("const a = `\nwords\n`;\nb();\n") == [(1, 3), (4, 4)]
    assert cut("/*\n| The name isn't here: `a\n*/\nb();\n") == [(1, 3), (4, 4)]
    assert cut("/* one */\nb();\n{/*\n one\n*/}\nc();\n") == [(1, 1), (2, 2), (3, 5), (6, 6)]
    assert cut("find('src/*.ts')\nb\n/*) c ;;\nd\n") == [(1, 1), (2, 2), (3, 3), (4, 4)], "no comment opens here"
    assert cut("function f()\n{\n  a();\n}\nb();\n") == [(1, 4), (5, 5)]
    assert cut("// why\n{\n  a();\n}\n") == [(1, 1), (2, 4)], "a block by itself"
    assert cut("  // why\n  {\n    a();\n  }\n") == [(1, 1), (2, 4)] and cut("  a, // why\n  {\n    b\n  }\n") == [(1, 1), (2, 4)]
    assert cut("// the `name\na();\nb('`');\nc();\n") == [(1, 1), (2, 2), (3, 3), (4, 4)], "a mark in a comment opens no text"
    assert cut("# the `name\na\nb=`c`\n") == [(1, 1), (2, 2), (3, 3)] and cut("echo \\`a\nb\necho \\`c\n") == [(1, 1), (2, 2), (3, 3)]
    assert cut("a(`\\`)\nb\nc(`d`)\n", "cart.go") == [(1, 1), (2, 2), (3, 3)], "in Go, a backslash escapes nothing there"
    assert cut("a(/[/`]/g)\nb\nreturn /`/\nc(a / b, '`')\nd\n") == [(1, 1), (2, 2), (3, 3), (4, 4), (5, 5)], "a regular expression holds a mark"
    assert cut("a = b / `\nwords / b`\nc\n") == [(1, 2), (3, 3)], "a division is none"
    assert cut("a = 1  # the `name\nb\nc('`')\nd = \"\"\"a \\\"\"\"\nwords\"\"\"\n", "cart.py") == [(1, 1), (2, 2), (3, 3), (4, 5)]
    assert cut("[\n  {\n    a\n  },\n  {\n    b\n  }\n") == [(1, 7)] and cut("  },\n  {\n    b\n  }\n") == [(2, 4)]
    assert cut("}\n  a\n") == [(2, 2)]
    assert cut("start: 1,\nend: 2,\ndone: true\n") == [(1, 1), (2, 2), (3, 3)], "a field that has the name of a word of the shell"
    assert without.lines_of("a\r\nb\x0cc\u2028d".encode()) == ["a\r\n", "b\x0cc\u2028d"], "as Git counts lines"


@shop
def test_a_mark_that_opens_no_text(shop):
    """Before, the code below was taken for words: it was not tried, and the answer was that a test holds each part."""
    for name, mark in (("src/word.py", "x = 1  # a ` mark"), ("src/word.js", "x = text.replace(/`/g, y)")):
        shop.write(name, f"first = 1\n{mark}\nlast = 1\nz = f(\"`\")\n"), shop.commit()
        shop.write(name, f"first = 2\n{mark}\nfree = 3\nlast = 1\nz = f(\"`\")\n")
        shop.expect(1, f"stays green without:\n  {name}:3  free = 3\n", words=("--base", "HEAD"), tests=("grep", "-q", "first = 2", name)), shop.commit()


def test_quiet():
    """Each line marked with < is a type, a comment or words, and each other one is code."""
    text = """import {<
  total,<
} from './cart'
export interface Cart {<
  coupon?: {<
    old: boolean<
  }
  prices: number[]<
}
type State =<
  | 'open'<
  | 'paid'<
async function pay(options: {
  cart: Cart;<
  done: (state: State) => void;<
  how: { card: string; code: number };<
  first = 3;
  fail: free(cart);
}, retry?: number) {
  const plan = {
    description: "Pay the cart",<
    title: `${retry} times`,
    label: names.pay,
    label: "paid",
    hint: "Paid: " + total,
    help: 'It is "paid" now',<
    caption: "Don't pay twice",<
    price: 1, when: () => { go(); } };
  switch (plan.price) {
    default: return ask(cart,
      retry: 2);
  }
  type Local = Cart<
  {/* the total */}<
  { /a/.test(b) }
}
""".splitlines(keepends=True)
    code = [line.replace("<\n", "\n") for line in text]
    closes = [line for line in code if without.CLOSES.match(line)]
    wrong = [line for line, marked in zip(code, text) if line not in closes and without.quiet("cart.ts", code, code.index(line)) != marked.endswith("<\n")]
    assert not wrong, wrong
    assert without.quiet("cart.php", ["declare(strict_types=1);\n"], 0) and not without.quiet("cart.php", ["declare(ticks=1);\n"], 0)
    assert without.quiet("cart.php", ["namespace Shop\\Cart;\n"], 0) and not without.quiet("cart.cpp", ["namespace shop {\n"], 0)
    assert not without.quiet("cart.c", ["fail: return 1;\n"], 0) and not without.quiet("cli.py", ['help="The cart to pay", type=int)\n'], 0)
    old, new = '<p class="a">{total}</p>', "<p\n  class = 'b c'\n>{total}</p>"
    assert without.alike("cart.vue", [new], [old]) and without.alike("cart.tsx", [new.replace("class", "className")], ["<p className={big(a)}>{total}</p>"])
    assert not without.alike("cart.tsx", [new], [old.replace("total", "price")])
    assert not without.alike("page.ts", ["find(' class=\"a\"')"], ["find(' class=\"b\"')"]), "a text of a program, not an element"


if __name__ == "__main__":
    tests = [value for name, value in list(globals().items()) if name.startswith("test_")]
    for test in tests:
        test()
    print(f"without: {len(tests)} of {len(tests)} pass")
