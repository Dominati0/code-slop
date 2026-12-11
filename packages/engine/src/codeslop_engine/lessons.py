"""Learning mode (``codeslop analyze --learn``): one short concept and one small exercise per rule.

Written for students: the concept says, in two or three sentences, the idea behind the rule; the exercise is a
few lines of code to rewrite, with the answer kept apart so it can be tried first. Every text exists in English
(``en``) and Indonesian (``id``). Exercises come in the languages the rule covers (``c`` also serves C++,
``javascript`` also TypeScript); Java and Go fall back to the closest syntax when a rule has no exercise of
their own.
"""

from __future__ import annotations

from dataclasses import dataclass

LANGUAGES = ("en", "id")


@dataclass(frozen=True)
class Lesson:
    rule_id: str
    concept: dict[str, str]  # natural language -> text
    task: dict[str, str]  # what to do with the exercise code
    code: dict[str, str]  # programming language -> exercise code
    answer: dict[str, str]  # programming language -> a correct rewrite


_FAMILY = {"cpp": ("cpp", "c"), "c": ("c", "cpp"), "typescript": ("javascript", "python"),
           "javascript": ("javascript", "python"), "python": ("python",), "java": ("java", "c", "javascript"),
           "go": ("go", "c", "python")}


def exercise_for(lesson: Lesson, language: str) -> tuple[str, str, str]:
    """(language, code, answer) of the exercise closest to ``language``."""
    for candidate in (*_FAMILY.get(language, ()), *lesson.code):
        if candidate in lesson.code:
            return candidate, lesson.code[candidate], lesson.answer[candidate]
    raise KeyError(lesson.rule_id)


def lesson(rule_id: str) -> Lesson | None:
    return LESSONS.get(rule_id)


def _l(rule_id: str, en: str, id_: str, task_en: str, task_id: str, **exercises: tuple[str, str]) -> None:
    LESSONS[rule_id] = Lesson(rule_id, {"en": en, "id": id_}, {"en": task_en, "id": task_id},
                              {k: v[0] for k, v in exercises.items()}, {k: v[1] for k, v in exercises.items()})


LESSONS: dict[str, Lesson] = {}

_FIX = ("Rewrite it without the problem.", "Tulis ulang tanpa masalah itu.")

_l("CS001",
   "A variable that is written but never read is dead weight: the reader looks for where it matters and finds "
   "nothing. Often it is the leftover of an earlier version, or a sign that a result was forgotten.",
   "Variabel yang diisi tapi tidak pernah dibaca hanya jadi beban: pembaca mencari di mana ia dipakai dan tidak "
   "menemukan apa-apa. Biasanya ini sisa versi lama, atau tanda ada hasil yang lupa dipakai.",
   "Remove what is never read.", "Hapus yang tidak pernah dibaca.",
   c=("int area(int w, int h) {\n    int temp = 0;\n    int result = w * h;\n    return w * h;\n}",
      "int area(int w, int h) {\n    return w * h;\n}"),
   python=("def area(w, h):\n    temp = 0\n    result = w * h\n    return w * h",
           "def area(w, h):\n    return w * h"))
_l("CS002",
   "After `return`, `break`, `continue` (or `raise` / `throw`) control leaves the block, so the lines below can "
   "never run. They mislead: it looks like they do something.",
   "Setelah `return`, `break`, `continue` (atau `raise` / `throw`), program keluar dari blok, jadi baris di "
   "bawahnya tidak akan pernah dijalankan. Baris itu menyesatkan: kelihatannya melakukan sesuatu.",
   "Find the line that never runs and decide: delete it, or move it before the `return`.",
   "Cari baris yang tidak pernah jalan, lalu putuskan: hapus, atau pindahkan sebelum `return`.",
   c=('int twice(int x) {\n    return x * 2;\n    printf("done\\n");\n}',
      'int twice(int x) {\n    printf("done\\n");  /* if it should print */\n    return x * 2;\n}'),
   python=('def twice(x):\n    return x * 2\n    print("done")',
           'def twice(x):\n    print("done")  # if it should print\n    return x * 2'))
_l("CS003",
   "Computing the same expression twice costs time and invites bugs: change one copy and forget the other. Give "
   "the value a name once and reuse it.",
   "Menghitung ekspresi yang sama dua kali membuang waktu dan mengundang bug: satu salinan diubah, yang lain "
   "lupa. Simpan nilainya sekali dalam variabel, lalu pakai ulang.",
   *_FIX,
   python=("total = price * qty * 1.11\nprint(price * qty * 1.11)",
           "total = price * qty * 1.11\nprint(total)"))
_l("CS004",
   "Each nested block adds one more condition the reader must hold in mind. Past three or four levels, code is "
   "hard to follow. Return early (guard clauses) or move the inner part into a function.",
   "Setiap blok bersarang menambah satu syarat yang harus diingat pembaca. Lebih dari tiga atau empat tingkat, "
   "kode jadi sulit diikuti. Gunakan `return` lebih awal (guard clause) atau pindahkan bagian dalam ke fungsi.",
   "Flatten it with early returns.", "Ratakan dengan `return` lebih awal.",
   c=("int check(int a, int b) {\n    if (a > 0) {\n        if (b > 0) {\n            if (a > b) {\n"
      "                return 1;\n            }\n        }\n    }\n    return 0;\n}",
      "int check(int a, int b) {\n    if (a <= 0 || b <= 0) return 0;\n    return a > b;\n}"),
   python=("def check(a, b):\n    if a > 0:\n        if b > 0:\n            if a > b:\n                return True\n"
           "    return False",
           "def check(a, b):\n    if a <= 0 or b <= 0:\n        return False\n    return a > b"))
_l("CS005",
   "Cyclomatic complexity counts the independent paths through a function: every `if`, loop, `case`, `&&` and "
   "`||` adds one. Many paths mean many cases to test and to keep in your head. Split the function by task.",
   "Cyclomatic complexity menghitung jalur berbeda di dalam fungsi: setiap `if`, perulangan, `case`, `&&`, dan "
   "`||` menambah satu. Banyak jalur berarti banyak kasus yang harus diuji dan diingat. Pecah fungsi per tugas.",
   "Replace the chain of `if`s with a table.", "Ganti rantai `if` dengan tabel.",
   c=('const char *day(int d) {\n    if (d == 1) return "Mon";\n    else if (d == 2) return "Tue";\n'
      '    else if (d == 3) return "Wed";\n    /* ... */\n    return "?";\n}',
      'const char *day(int d) {\n    static const char *names[] = {"?", "Mon", "Tue", "Wed", "Thu", "Fri", '
      '"Sat", "Sun"};\n    return (d >= 1 && d <= 7) ? names[d] : "?";\n}'),
   python=('def day(d):\n    if d == 1:\n        return "Mon"\n    elif d == 2:\n        return "Tue"\n'
           '    # ...\n    return "?"',
           'NAMES = {1: "Mon", 2: "Tue", 3: "Wed", 4: "Thu", 5: "Fri", 6: "Sat", 7: "Sun"}\n\n'
           'def day(d):\n    return NAMES.get(d, "?")'))
_l("CS006",
   "A loop repeats its body n times. If the body calls something that walks the whole input (like `len`, "
   "`sum`, `max`) on data that does not change, that work is repeated n times for the same answer: O(n²) "
   "instead of O(n). Compute it once, before the loop.",
   "Perulangan mengulang isinya n kali. Kalau di dalamnya ada pemanggilan yang menelusuri seluruh data (seperti "
   "`len`, `sum`, `max`) pada data yang tidak berubah, pekerjaan itu diulang n kali untuk jawaban yang sama: "
   "O(n²), bukan O(n). Hitung sekali sebelum perulangan.",
   "Move the repeated work out of the loop.", "Pindahkan pekerjaan berulang ke luar perulangan.",
   python=("for x in xs:\n    if x == max(xs):\n        print(x)",
           "biggest = max(xs)\nfor x in xs:\n    if x == biggest:\n        print(x)"))
_l("CS007",
   "A class with only a constructor and one method is a function wearing a costume: you create an object just "
   "to call one thing on it. A plain function is shorter and says the same.",
   "Class yang hanya berisi konstruktor dan satu method sebenarnya fungsi yang 'berkostum': kamu membuat objek "
   "hanya untuk memanggil satu hal. Fungsi biasa lebih pendek dan artinya sama.",
   "Turn the class into a function.", "Ubah class itu menjadi fungsi.",
   python=("class Greeter:\n    def __init__(self, name):\n        self.name = name\n\n    def greet(self):\n"
           "        return f\"Hi {self.name}\"\n\nprint(Greeter(\"Ana\").greet())",
           "def greet(name):\n    return f\"Hi {name}\"\n\nprint(greet(\"Ana\"))"),
   javascript=("class Greeter {\n  constructor(name) { this.name = name; }\n  greet() { return `Hi ${this.name}`; }\n"
               "}\nconsole.log(new Greeter('Ana').greet());",
               "const greet = (name) => `Hi ${name}`;\nconsole.log(greet('Ana'));"))
_l("CS008",
   "Checking `x in some_list` looks at every element until it finds `x`: O(n). Inside a loop over n items that "
   "makes O(n²). A set (or a dict, or `std::unordered_set`) answers the same question in about one step.",
   "Mengecek `x in list` memeriksa satu per satu sampai ketemu: O(n). Di dalam perulangan sebanyak n, totalnya "
   "O(n²). Set (atau dict, atau `std::unordered_set`) menjawab pertanyaan yang sama dalam kira-kira satu langkah.",
   "Make the lookup constant-time.", "Buat pencariannya jadi satu langkah.",
   python=("seen = []\nfor x in data:\n    if x not in seen:\n        seen.append(x)",
           "seen = set()\nunique = []\nfor x in data:\n    if x not in seen:\n        seen.add(x)\n"
           "        unique.append(x)"),
   javascript=("const seen = [];\nfor (const x of data) {\n  if (!seen.includes(x)) seen.push(x);\n}",
               "const seen = new Set();\nfor (const x of data) seen.add(x);"),
   cpp=("std::vector<int> seen;\nfor (int x : data)\n    if (std::find(seen.begin(), seen.end(), x) == seen.end())\n"
        "        seen.push_back(x);",
        "std::unordered_set<int> seen;\nfor (int x : data) seen.insert(x);"))
_l("CS009",
   "Looping over positions (`range(len(xs))`, `i < v.size()`) only to read `xs[i]` is the long way of looping "
   "over the elements. Loop over the elements directly; use `enumerate` when you also need the index.",
   "Perulangan lewat indeks (`range(len(xs))`, `i < v.size()`) hanya untuk membaca `xs[i]` adalah cara panjang. "
   "Langsung saja ulang elemennya; pakai `enumerate` kalau indeksnya juga dibutuhkan.",
   *_FIX,
   python=("for i in range(len(names)):\n    print(i, names[i])",
           "for i, name in enumerate(names):\n    print(i, name)"),
   javascript=("for (let i = 0; i < names.length; i++) {\n  console.log(names[i]);\n}",
               "for (const name of names) {\n  console.log(name);\n}"),
   cpp=("for (size_t i = 0; i < names.size(); i++)\n    std::cout << names[i] << '\\n';",
        "for (const auto &name : names)\n    std::cout << name << '\\n';"))
_l("CS010",
   "Strings are immutable in Python: `s += x` builds a brand-new string and copies everything so far. In a loop "
   "that copying adds up to O(n²). Collect the pieces in a list and `''.join` them once.",
   "String di Python tidak bisa diubah: `s += x` membuat string baru dan menyalin semua isi sebelumnya. Dalam "
   "perulangan, penyalinan itu menumpuk jadi O(n²). Kumpulkan potongannya di list, lalu `''.join` sekali.",
   *_FIX,
   python=("out = \"\"\nfor w in words:\n    out += w + \",\"",
           "out = \"\".join(w + \",\" for w in words)"))
_l("CS011",
   "A function that only passes its arguments unchanged to another function adds a name to learn and a "
   "call to follow, and nothing else. Call the real function directly.",
   "Fungsi yang hanya meneruskan argumennya tanpa diubah ke fungsi lain cuma menambah nama yang harus dipelajari, "
   "tanpa manfaat. Panggil langsung fungsi aslinya.",
   "Remove the wrapper.", "Hapus pembungkusnya.",
   python=("def get_length(s):\n    return len(s)\n\nprint(get_length(name))", "print(len(name))"),
   javascript=("function log(msg) {\n  return console.log(msg);\n}\nlog('hi');", "console.log('hi');"))
_l("CS012",
   "A comparison already *is* a boolean. `if (c) return true; else return false;` and `x == true` say the "
   "same thing as `return c;` and `x`, with more room for mistakes.",
   "Perbandingan itu sendiri sudah bernilai boolean. `if (c) return true; else return false;` dan `x == true` "
   "artinya sama dengan `return c;` dan `x`, hanya lebih panjang dan lebih mudah salah.",
   *_FIX,
   c=("bool is_adult(int age) {\n    if (age >= 18) {\n        return true;\n    } else {\n        return false;\n"
      "    }\n}",
      "bool is_adult(int age) {\n    return age >= 18;\n}"),
   python=("def is_adult(age):\n    if age >= 18:\n        return True\n    else:\n        return False",
           "def is_adult(age):\n    return age >= 18"))
_l("CS013",
   "A bare `except:` catches *everything*, also Ctrl+C (KeyboardInterrupt) and `sys.exit()`. Your program can "
   "no longer be stopped, and real bugs vanish. Catch the error you expect.",
   "`except:` tanpa nama menangkap *semua* hal, termasuk Ctrl+C (KeyboardInterrupt) dan `sys.exit()`. "
   "Program tidak bisa dihentikan dan bug sungguhan hilang tanpa jejak. Tangkap error yang memang kamu harapkan.",
   "Catch only the error that can happen here.", "Tangkap hanya error yang mungkin terjadi di sini.",
   python=("try:\n    n = int(text)\nexcept:\n    n = 0",
           "try:\n    n = int(text)\nexcept ValueError:\n    n = 0"))
_l("CS014",
   "A default value like `[]` is created once, when the function is defined, and then shared by every call. "
   "Appending to it in one call changes it for the next. Use `None` and create the list inside.",
   "Nilai default seperti `[]` dibuat sekali saja, saat fungsi didefinisikan, lalu dipakai bersama oleh semua "
   "pemanggilan. Menambah isinya di satu panggilan mengubahnya untuk panggilan berikutnya. Pakai `None`, lalu buat "
   "list-nya di dalam fungsi.",
   *_FIX,
   python=("def add(item, bag=[]):\n    bag.append(item)\n    return bag",
           "def add(item, bag=None):\n    if bag is None:\n        bag = []\n    bag.append(item)\n    return bag"))
_l("CS015",
   "A long function does many things, so it is hard to name, test and reuse. If you can describe parts of it "
   "with a sentence (\"read the input\", \"compute the total\"), each part can be its own function.",
   "Fungsi yang panjang melakukan banyak hal, jadi sulit diberi nama, diuji, dan dipakai ulang. Kalau bagiannya "
   "bisa dijelaskan dengan satu kalimat (\"baca input\", \"hitung total\"), jadikan tiap bagian fungsi sendiri.",
   "Split `main` into functions named after what each part does.",
   "Pecah `main` menjadi fungsi-fungsi yang namanya sesuai tugasnya.",
   c=("int main(void) {\n    /* 20 lines that read the scores */\n    /* 15 lines that compute the average */\n"
      "    /* 10 lines that print the report */\n}",
      "int main(void) {\n    int scores[MAX];\n    int n = read_scores(scores, MAX);\n"
      "    double avg = average(scores, n);\n    print_report(scores, n, avg);\n    return 0;\n}"))
_l("CS016",
   "Many parameters are easy to pass in the wrong order and hard to remember. Values that travel together "
   "usually belong together: put them in a struct, a class or a dict.",
   "Parameter yang terlalu banyak mudah tertukar urutannya dan sulit diingat. Nilai yang selalu dipakai bersama "
   "sebaiknya disatukan: dalam struct, class, atau dict.",
   "Group the parameters that belong together.", "Satukan parameter yang saling berkaitan.",
   c=("void draw(int x, int y, int w, int h, int r, int g, int b);",
      "struct rect { int x, y, w, h; };\nstruct color { int r, g, b; };\n"
      "void draw(struct rect area, struct color c);"),
   python=("def draw(x, y, w, h, r, g, b): ...",
           "@dataclass\nclass Rect:\n    x: int\n    y: int\n    w: int\n    h: int\n\n"
           "def draw(area: Rect, color: tuple[int, int, int]): ..."))
_l("CS017",
   "An empty `catch` / `except: pass` swallows the error: the program goes on with wrong data and nobody knows "
   "why. At least report it, or let it propagate.",
   "`catch` kosong atau `except: pass` menelan error: program lanjut dengan data yang salah dan tidak ada yang "
   "tahu kenapa. Minimal laporkan errornya, atau biarkan diteruskan.",
   *_FIX,
   python=("try:\n    save(data)\nexcept OSError:\n    pass",
           "try:\n    save(data)\nexcept OSError as e:\n    print(f\"could not save: {e}\")"),
   javascript=("try {\n  save(data);\n} catch (e) {}",
               "try {\n  save(data);\n} catch (e) {\n  console.error('could not save', e);\n}"))
_l("CS018",
   "A loop whose bounds make it run exactly once is not a loop: it is the body written in a confusing way. "
   "Write the body once.",
   "Perulangan yang batasnya membuat ia jalan tepat satu kali sebenarnya bukan perulangan, hanya isi yang "
   "ditulis dengan cara membingungkan. Tulis isinya sekali saja.",
   *_FIX,
   c=('for (int i = 0; i < 1; i++) {\n    printf("hello\\n");\n}', 'printf("hello\\n");'),
   python=('for i in range(1):\n    print("hello")', 'print("hello")'))
_l("CS019",
   "`x == x` is always true (and `x != x` always false), except for NaN. It is almost always a typo for "
   "comparing two different things. To test for NaN, say so: `isnan(x)`.",
   "`x == x` selalu benar (dan `x != x` selalu salah), kecuali untuk NaN. Hampir selalu ini salah ketik: "
   "maksudnya membandingkan dua hal yang berbeda. Untuk mengecek NaN, tulis jelas: `isnan(x)`.",
   "Find the typo.", "Temukan salah ketiknya.",
   c=("if (a.x == a.x && a.y == b.y) { /* same point */ }", "if (a.x == b.x && a.y == b.y) { /* same point */ }"),
   python=("same = p.x == p.x and p.y == q.y", "same = p.x == q.x and p.y == q.y"))
_l("CS020",
   "`if (a) { if (b) { ... } }` with no `else` is the same as `if (a && b) { ... }`. One condition is easier to "
   "read than two nested ones.",
   "`if (a) { if (b) { ... } }` tanpa `else` sama dengan `if (a && b) { ... }`. Satu syarat lebih mudah dibaca "
   "daripada dua yang bersarang.",
   "Merge the two `if`s.", "Gabungkan kedua `if`.",
   c=('if (age >= 17) {\n    if (has_id) {\n        printf("ok\\n");\n    }\n}',
      'if (age >= 17 && has_id) {\n    printf("ok\\n");\n}'),
   python=('if age >= 17:\n    if has_id:\n        print("ok")', 'if age >= 17 and has_id:\n    print("ok")'))
_l("CS021",
   "Big decorative banners (`/* ===== ADD ===== */`) above every function repeat the function's name and push "
   "code off the screen. A good function name is the heading; keep comments for *why*.",
   "Banner hiasan besar (`/* ===== TAMBAH ===== */`) di atas setiap fungsi hanya mengulang nama fungsinya dan "
   "membuat kode makin panjang. Nama fungsi yang baik sudah jadi judulnya; simpan komentar untuk menjelaskan "
   "*kenapa*.",
   "Remove the noise, keep what explains.", "Buang hiasannya, simpan yang menjelaskan.",
   c=("/* ================ ADD ================ */\nint add(int a, int b) { return a + b; }",
      "int add(int a, int b) { return a + b; }"),
   python=("# ============ ADD ============\ndef add(a, b):\n    return a + b", "def add(a, b):\n    return a + b"))
_l("CS022",
   "Assigning a variable the value it already has does nothing. It suggests the author was not sure what the "
   "value was at that point, which is worth checking.",
   "Mengisi variabel dengan nilai yang sudah dimilikinya tidak melakukan apa-apa. Ini tanda penulisnya tidak "
   "yakin nilainya saat itu, jadi perlu dicek.",
   "Remove the assignment that changes nothing.", "Hapus pengisian yang tidak mengubah apa pun.",
   c=("int count = 0;\ncount = 0;\nfor (int i = 0; i < n; i++) count += a[i] > 0;",
      "int count = 0;\nfor (int i = 0; i < n; i++) count += a[i] > 0;"))
_l("CS023",
   "A temporary that only copies another variable, or that is returned right after it is assigned, adds a "
   "name without adding meaning. Use the value directly.",
   "Variabel sementara yang hanya menyalin variabel lain, atau langsung di-`return` setelah diisi, menambah nama "
   "tanpa menambah arti. Pakai nilainya langsung.",
   *_FIX,
   c=("int square(int x) {\n    int result = x * x;\n    return result;\n}",
      "int square(int x) {\n    return x * x;\n}"),
   python=("def square(x):\n    result = x * x\n    return result", "def square(x):\n    return x * x"))
_l("CS024",
   "A loop that only changes variables nobody reads afterwards does no useful work: the compiler may even "
   "delete it. Either use its result or remove it.",
   "Perulangan yang hanya mengubah variabel yang tidak dibaca setelahnya tidak menghasilkan apa-apa: compiler "
   "bahkan bisa menghapusnya. Pakai hasilnya, atau hapus perulangannya.",
   "Use the result, or remove the loop.", "Pakai hasilnya, atau hapus perulangannya.",
   c=('int sum = 0;\nfor (int i = 0; i < n; i++) sum += a[i];\nprintf("done\\n");',
      'int sum = 0;\nfor (int i = 0; i < n; i++) sum += a[i];\nprintf("sum = %d\\n", sum);'))
_l("CS025",
   "`#include` copies a whole header into your file. If nothing from it is used, it only slows compilation and "
   "misleads the reader about what the file needs. Each header has its functions: `printf` → <stdio.h>, "
   "`strlen` → <string.h>, `malloc` → <stdlib.h>, `sqrt` → <math.h>.",
   "`#include` menyalin seluruh header ke filemu. Kalau tidak ada isinya yang dipakai, ia hanya memperlambat "
   "kompilasi dan menyesatkan pembaca tentang apa yang dibutuhkan file. Tiap header punya fungsinya: `printf` → "
   "<stdio.h>, `strlen` → <string.h>, `malloc` → <stdlib.h>, `sqrt` → <math.h>.",
   "Which includes does this program need?", "Include mana yang benar-benar dibutuhkan program ini?",
   c=('#include <stdio.h>\n#include <stdlib.h>\n#include <math.h>\n#include <string.h>\n\n'
      'int main(void) {\n    printf("%zu\\n", strlen("hi"));\n    return 0;\n}',
      '#include <stdio.h>\n#include <string.h>\n\nint main(void) {\n    printf("%zu\\n", strlen("hi"));\n'
      '    return 0;\n}'))
_l("CS026",
   "A function, macro or type defined but never used is dead code: it must still be read, compiled and kept "
   "correct, for nothing. Delete it; version control remembers it.",
   "Fungsi, macro, atau tipe yang didefinisikan tapi tidak pernah dipakai adalah kode mati: tetap harus dibaca, "
   "dikompilasi, dan dirawat, tanpa guna. Hapus saja; git tetap menyimpannya.",
   "Remove what is never used.", "Hapus yang tidak pernah dipakai.",
   c=("#define PI 3.14\nstatic int helper(int x) { return x + 1; }\nint main(void) { return 0; }",
      "int main(void) { return 0; }"))
_l("CS027",
   "Writing into a temporary buffer and then copying it into the real one does the work twice and doubles the "
   "chance of an overflow. Write into the destination directly.",
   "Menulis ke buffer sementara lalu menyalinnya ke buffer tujuan berarti bekerja dua kali dan menggandakan "
   "risiko overflow. Tulis langsung ke tujuannya.",
   *_FIX,
   c=('char tmp[64];\nsnprintf(tmp, sizeof tmp, "Hi %s", name);\nstrcpy(msg, tmp);',
      'snprintf(msg, sizeof msg, "Hi %s", name);'))
_l("CS028",
   "An array in C has a fixed size, and functions like `scanf(\"%s\")`, `gets`, `strcpy` and `sprintf` do not "
   "know it: they keep writing as long as the input goes on. A long input then writes past the end of the array "
   "(a buffer overflow), which can crash the program or be exploited. Always give the limit: `%49s` for "
   "`char s[50]` (one byte is kept for the closing `\\0`), `fgets(s, sizeof s, stdin)`, `snprintf`.",
   "Array di C ukurannya tetap, dan fungsi seperti `scanf(\"%s\")`, `gets`, `strcpy`, dan `sprintf` tidak tahu "
   "ukuran itu: mereka terus menulis selama input masih ada. Input yang panjang akan menulis melewati ujung "
   "array (buffer overflow), yang bisa membuat program crash atau dibobol. Selalu beri batasnya: `%49s` untuk "
   "`char s[50]` (satu byte disisakan untuk penutup `\\0`), `fgets(s, sizeof s, stdin)`, `snprintf`.",
   "Make every read and copy respect the buffer size.",
   "Buat setiap pembacaan dan penyalinan menghormati ukuran buffer.",
   c=('char city[30];\nchar copy[30];\nscanf("%s", city);\nstrcpy(copy, city);',
      'char city[30];\nchar copy[30];\nscanf("%29s", city);\nsnprintf(copy, sizeof copy, "%s", city);'))
_l("CS029",
   "The size you pass (`%99s`, `fgets(s, 100, ...)`) is the only thing that stops the write at the end of the "
   "buffer. If it is bigger than the buffer, it protects nothing. Tie the size to the buffer with `sizeof`, so it "
   "stays right when the array changes. Careful: `sizeof` of a *pointer* is 8, not the size of the array it "
   "points to.",
   "Ukuran yang kamu berikan (`%99s`, `fgets(s, 100, ...)`) adalah satu-satunya penghenti penulisan di ujung "
   "buffer. Kalau lebih besar dari buffernya, ia tidak melindungi apa pun. Ikat ukuran ke buffer dengan "
   "`sizeof`, supaya tetap benar ketika ukuran array diubah. Hati-hati: `sizeof` dari *pointer* bernilai 8, "
   "bukan ukuran array yang ditunjuknya.",
   "Fix both sizes.", "Perbaiki kedua ukurannya.",
   c=('char s[20];\nscanf("%99s", s);\nfgets(s, 100, stdin);',
      'char s[20];\nscanf("%19s", s);\nfgets(s, sizeof s, stdin);'))
_l("CS030",
   "`malloc`, `calloc`, `realloc` and `fopen` return NULL when they fail (no memory, missing file). Using the "
   "result without checking turns that failure into a crash. Check right after the call.",
   "`malloc`, `calloc`, `realloc`, dan `fopen` mengembalikan NULL kalau gagal (memori habis, file tidak ada). "
   "Memakai hasilnya tanpa dicek mengubah kegagalan itu menjadi crash. Cek tepat setelah dipanggil.",
   "Add the missing check.", "Tambahkan pengecekan yang hilang.",
   c=('FILE *f = fopen("data.txt", "r");\nfscanf(f, "%d", &n);',
      'FILE *f = fopen("data.txt", "r");\nif (f == NULL) {\n    perror("data.txt");\n    return 1;\n}\n'
      'fscanf(f, "%d", &n);'))
_l("CS031",
   "Comments like \"in a real application you would...\" or \"replace with actual logic\" admit that the code is "
   "a placeholder. Either write the real thing, or make the gap loud (an error, a TODO with an issue), never "
   "quietly ship the stand-in.",
   "Komentar seperti \"di aplikasi nyata kamu akan...\" atau \"ganti dengan logika sebenarnya\" mengaku bahwa "
   "kodenya hanya pengganti sementara. Tulis versi sebenarnya, atau buat kekurangannya terlihat jelas (error, "
   "TODO dengan catatan), jangan diam-diam membiarkannya.",
   "Make the missing part explicit.", "Buat bagian yang belum ada menjadi jelas.",
   python=("def charge(card, amount):\n    # In a real application, you would call the payment API here\n"
           "    return True",
           "def charge(card, amount):\n    raise NotImplementedError(\"payment API not connected yet\")"))
_l("CS032",
   "A `try` whose only handler re-throws what it caught (`except Exception as e: raise e`) does exactly what "
   "having no `try` would do, with more lines. Remove it, or add real handling.",
   "`try` yang handler-nya hanya melempar ulang apa yang ditangkap (`except Exception as e: raise e`) sama saja "
   "dengan tanpa `try`, hanya lebih panjang. Hapus, atau tambahkan penanganan sungguhan.",
   *_FIX,
   python=("try:\n    data = load(path)\nexcept Exception as e:\n    raise e", "data = load(path)"),
   javascript=("try {\n  data = load(path);\n} catch (e) {\n  throw e;\n}", "data = load(path);"))
_l("CS033",
   "`strlen(s)` counts characters one by one until `\\0`: it takes n steps. In a loop condition it runs on every "
   "iteration, so the loop does n × n steps (O(n²)). Count once before the loop, or stop at the terminator.",
   "`strlen(s)` menghitung karakter satu per satu sampai `\\0`: butuh n langkah. Di syarat perulangan, ia "
   "dijalankan di setiap putaran, jadi totalnya n × n langkah (O(n²)). Hitung sekali sebelum perulangan, atau "
   "berhenti saat bertemu `\\0`.",
   "Make the loop O(n).", "Buat perulangannya O(n).",
   c=("for (int i = 0; i < strlen(s); i++) {\n    if (s[i] == ' ') spaces++;\n}",
      "size_t len = strlen(s);\nfor (size_t i = 0; i < len; i++) {\n    if (s[i] == ' ') spaces++;\n}\n"
      "/* or: for (size_t i = 0; s[i] != '\\0'; i++) */"))
_l("CS034",
   "A Python list is an array: `pop(0)` and `insert(0, x)` shift every other element by one, n steps each. Used "
   "as a queue in a loop that is O(n²). `collections.deque` adds and removes at both ends in one step.",
   "List di Python adalah array: `pop(0)` dan `insert(0, x)` menggeser semua elemen lain, n langkah setiap kali. "
   "Dipakai sebagai antrean dalam perulangan, totalnya O(n²). `collections.deque` menambah dan mengambil di kedua "
   "ujung dalam satu langkah.",
   "Use the right data structure.", "Pakai struktur data yang tepat.",
   python=("queue = [start]\nwhile queue:\n    node = queue.pop(0)\n    queue.extend(neighbours(node))",
           "from collections import deque\n\nqueue = deque([start])\nwhile queue:\n    node = queue.popleft()\n"
           "    queue.extend(neighbours(node))"))
_l("CS035",
   "Sorting puts *every* element in order: O(n log n), plus a full copy. To get only the smallest or largest, "
   "one pass is enough: `min` and `max` are O(n) and copy nothing.",
   "Sorting mengurutkan *semua* elemen: O(n log n), ditambah salinan penuh. Untuk mendapat yang terkecil atau "
   "terbesar saja, satu kali lewat sudah cukup: `min` dan `max` itu O(n) dan tidak menyalin apa pun.",
   *_FIX,
   python=("cheapest = sorted(prices)[0]\nlongest = sorted(words, key=len)[-1]",
           "cheapest = min(prices)\nlongest = max(words, key=len)"))
_l("CS036",
   "`{...acc, [k]: v}` inside `reduce` copies the whole accumulator on every step, so building an object of n "
   "keys costs O(n²). Mutate one accumulator, or use `Object.fromEntries` / a `Map`.",
   "`{...acc, [k]: v}` di dalam `reduce` menyalin seluruh akumulator di setiap langkah, jadi membuat objek "
   "berisi n kunci butuh O(n²). Ubah satu akumulator saja, atau pakai `Object.fromEntries` / `Map`.",
   *_FIX,
   javascript=("const byId = users.reduce((acc, u) => ({ ...acc, [u.id]: u }), {});",
               "const byId = Object.fromEntries(users.map((u) => [u.id, u]));"))
_l("CS037",
   "Passing a `std::string` or `std::vector` by value copies all of it on every call. If the function only reads "
   "it, take a `const &`: same behaviour, no copy.",
   "Mengirim `std::string` atau `std::vector` secara by value menyalin seluruh isinya di setiap pemanggilan. "
   "Kalau fungsinya hanya membaca, pakai `const &`: perilakunya sama, tanpa salinan.",
   *_FIX,
   cpp=("int count_a(std::string s) {\n    return std::count(s.begin(), s.end(), 'a');\n}",
        "int count_a(const std::string &s) {\n    return std::count(s.begin(), s.end(), 'a');\n}"))
_l("CS038",
   "`std::endl` is `'\\n'` *plus a flush*: it forces the output to be written out right now. In a loop of n lines "
   "that is n slow system calls. Write `'\\n'` and let the stream flush when it needs to.",
   "`std::endl` itu `'\\n'` *ditambah flush*: memaksa output ditulis saat itu juga. Dalam perulangan n baris, "
   "itu berarti n system call yang lambat. Tulis `'\\n'` dan biarkan stream mem-flush sendiri saat perlu.",
   *_FIX,
   cpp=("for (int i = 0; i < n; i++)\n    std::cout << a[i] << std::endl;",
        "for (int i = 0; i < n; i++)\n    std::cout << a[i] << '\\n';"))
_l("CS039",
   "`free(NULL)` (and `delete nullptr`) safely does nothing, by the language standard. So `if (p) free(p);` tests "
   "something `free` already handles.",
   "`free(NULL)` (dan `delete nullptr`) dijamin aman dan tidak melakukan apa-apa menurut standar bahasa. Jadi "
   "`if (p) free(p);` mengecek hal yang sudah ditangani oleh `free`.",
   *_FIX,
   c=("if (p != NULL) {\n    free(p);\n}", "free(p);"))
_l("CS040",
   "Every `import` is a promise that the file uses it. Unused imports slow start-up and hide the dependencies "
   "that matter.",
   "Setiap `import` adalah janji bahwa file itu memakainya. Import yang tidak dipakai memperlambat program "
   "saat mulai dan menyembunyikan dependensi yang benar-benar penting.",
   "Keep only what is used.", "Sisakan hanya yang dipakai.",
   python=("import os\nimport sys\nimport math\n\nprint(math.sqrt(2))", "import math\n\nprint(math.sqrt(2))"))
_l("CS041",
   "Converting a value to the type it already has (`int(len(x))`, `str(f\"...\")`, `list(sorted(x))`) does nothing "
   "but cost a call. Know what each function returns: `len` → int, `sorted` → a new list.",
   "Mengubah nilai ke tipe yang sudah dimilikinya (`int(len(x))`, `str(f\"...\")`, `list(sorted(x))`) tidak "
   "melakukan apa-apa selain menambah pemanggilan. Kenali apa yang dikembalikan tiap fungsi: `len` → int, "
   "`sorted` → list baru.",
   *_FIX,
   python=("n = int(len(items))\nordered = list(sorted(items))", "n = len(items)\nordered = sorted(items)"))
_l("CS042",
   "`forEach` ignores what its callback returns, so with an `async` callback nobody waits for the promises: "
   "the code after the loop runs before the work is done, and errors are lost. Use `for...of` with `await`, or "
   "`await Promise.all(xs.map(...))`.",
   "`forEach` mengabaikan nilai kembalian callback-nya, jadi dengan callback `async` tidak ada yang menunggu "
   "promise-nya: kode setelah perulangan jalan sebelum pekerjaannya selesai, dan error hilang. Pakai `for...of` "
   "dengan `await`, atau `await Promise.all(xs.map(...))`.",
   *_FIX,
   javascript=("files.forEach(async (f) => {\n  await upload(f);\n});\nconsole.log('all uploaded');",
               "await Promise.all(files.map((f) => upload(f)));\nconsole.log('all uploaded');"))
_l("CS043",
   "By default `requests` waits forever for an answer. One server that never replies freezes your program. "
   "Always pass `timeout=` (seconds) and handle `requests.Timeout`.",
   "Secara default `requests` menunggu jawaban selamanya. Satu server yang tidak pernah membalas akan membuat "
   "programmu macet. Selalu berikan `timeout=` (dalam detik) dan tangani `requests.Timeout`.",
   *_FIX,
   python=("r = requests.get(url)", "try:\n    r = requests.get(url, timeout=10)\nexcept requests.Timeout:\n"
                                    "    print(\"server did not answer\")"))


# --------------------------------------------------------------------------------------------- Java and Go


def _more(rule_id: str, **exercises: tuple[str, str]) -> None:
    """Add Java / Go exercises to a lesson defined above."""
    old = LESSONS[rule_id]
    LESSONS[rule_id] = Lesson(rule_id, old.concept, old.task, {**old.code, **{k: v[0] for k, v in exercises.items()}},
                              {**old.answer, **{k: v[1] for k, v in exercises.items()}})


_more("CS002",
      go=('func twice(x int) int {\n\treturn x * 2\n\tfmt.Println("done")\n}',
          'func twice(x int) int {\n\tfmt.Println("done") // if it should print\n\treturn x * 2\n}'))
_more("CS008",
      java=("for (String name : names) {\n    if (banned.contains(name)) {  // banned is an ArrayList\n"
            "        count++;\n    }\n}",
            "Set<String> bannedSet = new HashSet<>(banned);\nfor (String name : names) {\n"
            "    if (bannedSet.contains(name)) {\n        count++;\n    }\n}"),
      go=("for _, name := range names {\n\tif slices.Contains(banned, name) {\n\t\tcount++\n\t}\n}",
          "bannedSet := make(map[string]struct{}, len(banned))\nfor _, b := range banned {\n"
          "\tbannedSet[b] = struct{}{}\n}\nfor _, name := range names {\n\tif _, ok := bannedSet[name]; ok {\n"
          "\t\tcount++\n\t}\n}"))
_more("CS009",
      java=("int total = 0;\nfor (int i = 0; i < prices.length; i++) {\n    total += prices[i];\n}",
            "int total = 0;\nfor (int price : prices) {\n    total += price;\n}"),
      go=("total := 0\nfor i := 0; i < len(prices); i++ {\n\ttotal += prices[i]\n}",
          "total := 0\nfor _, price := range prices {\n\ttotal += price\n}"))
_more("CS010",
      java=('String csv = "";\nfor (String item : items) {\n    csv += item + ",";\n}',
            'StringBuilder csv = new StringBuilder();\nfor (String item : items) {\n'
            '    csv.append(item).append(",");\n}\nString result = csv.toString();'),
      go=('csv := ""\nfor _, item := range items {\n\tcsv += item + ","\n}',
          'var b strings.Builder\nfor _, item := range items {\n\tb.WriteString(item)\n\tb.WriteString(",")\n}\n'
          'csv := b.String()'))
_more("CS012",
      java=("boolean isAdult(int age) {\n    if (age >= 18) {\n        return true;\n    } else {\n"
            "        return false;\n    }\n}",
            "boolean isAdult(int age) {\n    return age >= 18;\n}"),
      go=("func isAdult(age int) bool {\n\tif age >= 18 {\n\t\treturn true\n\t} else {\n\t\treturn false\n\t}\n}",
          "func isAdult(age int) bool {\n\treturn age >= 18\n}"))
_more("CS017",
      java=("try {\n    save(file);\n} catch (IOException e) {\n}",
            "try {\n    save(file);\n} catch (IOException e) {\n"
            "    throw new UncheckedIOException(\"could not save \" + file, e);\n}"))

_l("CS060",
   "In Java, `==` on two objects asks \"is this the very same object?\", not \"is the text the same?\". "
   "`name == \"admin\"` can work in a quick test (the compiler reuses literals) and then fail for text typed by "
   "the user. Compare text with `.equals`.",
   "Di Java, `==` pada dua objek bertanya \"apakah ini objek yang sama persis?\", bukan \"apakah teksnya "
   "sama?\". `name == \"admin\"` bisa berhasil saat dicoba sebentar (compiler memakai ulang literal) lalu gagal "
   "untuk teks yang diketik pengguna. Bandingkan teks dengan `.equals`.",
   *_FIX,
   java=('if (input == "yes") {\n    proceed();\n}', 'if ("yes".equals(input)) {\n    proceed();\n}'))
_l("CS061",
   "`e.printStackTrace()` is the placeholder an IDE writes for you. It prints the error and then carries on as "
   "if nothing happened, so the next line works with missing data. Decide what the failure means: tell the "
   "caller (rethrow), or recover on purpose.",
   "`e.printStackTrace()` adalah isian sementara yang dibuat otomatis oleh IDE. Ia mencetak error lalu jalan "
   "terus seolah tidak terjadi apa-apa, jadi baris berikutnya bekerja dengan data yang hilang. Putuskan apa arti "
   "kegagalan itu: beri tahu pemanggil (lempar ulang), atau pulihkan dengan sengaja.",
   *_FIX,
   java=("Config load(Path path) {\n    Config config = null;\n    try {\n        config = parse(path);\n"
         "    } catch (IOException e) {\n        e.printStackTrace();\n    }\n    return config;\n}",
         "Config load(Path path) {\n    try {\n        return parse(path);\n    } catch (IOException e) {\n"
         "        throw new UncheckedIOException(\"cannot read \" + path, e);\n    }\n}"))
_l("CS062",
   "`defer` runs when the whole function returns, not at the end of a loop iteration. Deferring `Close` inside "
   "a loop keeps every file open until the loop ends; with many files the program runs out of them. Put the "
   "body in its own function so each `defer` runs in time.",
   "`defer` dijalankan saat seluruh fungsi selesai, bukan di akhir setiap putaran perulangan. Menaruh "
   "`defer f.Close()` di dalam perulangan membuat semua file tetap terbuka sampai perulangan selesai; dengan "
   "banyak file, program kehabisan jatah file. Pindahkan isi perulangan ke fungsi sendiri supaya setiap `defer` "
   "jalan tepat waktu.",
   *_FIX,
   go=("for _, p := range paths {\n\tf, err := os.Open(p)\n\tif err != nil {\n\t\treturn err\n\t}\n"
       "\tdefer f.Close()\n\tprocess(f)\n}",
       "for _, p := range paths {\n\tif err := processFile(p); err != nil {\n\t\treturn err\n\t}\n}\n\n"
       "func processFile(p string) error {\n\tf, err := os.Open(p)\n\tif err != nil {\n\t\treturn err\n\t}\n"
       "\tdefer f.Close()\n\treturn process(f)\n}"))
_l("CS063",
   "`errors.New(fmt.Sprintf(...))` does in two calls what `fmt.Errorf(...)` does in one. `fmt.Errorf` can also "
   "wrap the original error with `%w`, so callers can still check it with `errors.Is`.",
   "`errors.New(fmt.Sprintf(...))` melakukan dalam dua pemanggilan apa yang dilakukan `fmt.Errorf(...)` dalam "
   "satu. `fmt.Errorf` juga bisa membungkus error aslinya dengan `%w`, jadi pemanggil tetap bisa memeriksanya "
   "dengan `errors.Is`.",
   *_FIX,
   go=('return errors.New(fmt.Sprintf("open %s: %v", path, err))', 'return fmt.Errorf("open %s: %w", path, err)'))
