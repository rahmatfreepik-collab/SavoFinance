"""Public-source downloads. Use --offline with the captured raw directory for research."""

import concurrent.futures, csv, datetime as dt, io, json, math, os, pathlib, re, subprocess, sys, zipfile
from zoneinfo import ZoneInfo
import xlrd
import time
from threading import Lock
from urllib.parse import urlsplit

bls_lock = Lock()


D = dt.date
today = dt.datetime.now(ZoneInfo("America/New_York")).date()
offline = "--offline" in sys.argv
root = pathlib.Path(__file__).resolve().parent
base = pathlib.Path(os.environ.get("CAL_CACHE", root / ".cache"))
base.mkdir(parents=True, exist_ok=True)
sources = {}


def add(file, url):
    sources[file] = url
    return url


def check(ok, message):
    if not ok:
        raise ValueError(message)


def fetch(f):
    p = base / f
    if offline:
        return p.read_bytes()
    temp = p.with_suffix(".tmp" + p.suffix)
    subprocess.run(
        [
            "curl",
            "-fsSL",
            "--user-agent",
            "FarrsalCalendar/1.0 (+https://farrsal.com/)",
            "--connect-timeout",
            "12",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--max-time",
            "65",
            "--max-filesize",
            "85000000",
            "--retry",
            "2",
            "-o",
            str(temp),
            sources[f],
        ],
        check=True,
    )
    temp.replace(p)
    return p.read_bytes()


B = "https://www.bls.gov/"
E = "https://www.eia.gov/"
F = "https://www.federalreserve.gov/monetarypolicy/"
W = "https://api.worldbank.org/v2/country/"
names = {
    "Consumer Price Index": "CPI",
    "Employment Situation": "NFP",
    "Producer Price Index": "PPI",
    "Employment Cost Index": "ECI",
    "Job Openings and Labor Turnover Survey": "JOLTS",
    "Productivity and Costs": "PROD",
    "U.S. Import and Export Price Indexes": "IMPORT",
}
slugs = dict(
    CPI="cpi",
    NFP="empsit",
    PPI="ppi",
    ECI="eci",
    JOLTS="jolts",
    PROD="prod2",
    IMPORT="ximpim",
)
archive = {
    k: ("productivity.o" if k == "PROD" else "arc" + v + ".a") for k, v in slugs.items()
}
for k, v in archive.items():
    add(v, B + "bls/news-release/" + ("prod" if k == "PROD" else slugs[k]) + ".htm")
for k, v in dict(
    oil="RWTCd", brent="RBRTEd", gas="EMM_EPMR_PTE_NUS_DPGw", stocks="WCESTUS1w"
).items():
    add(k + ".a", E + "dnav/pet/hist_xls/" + v + ".xls")
add("ng.m", E + "dnav/ng/hist_xls/RNGWHHDd.xls")
add("eia.a", E + "petroleum/supply/weekly/archive/")
add("current.x", B + "news.release/cpi.htm")
add("fed.a", F + "fomccalendars.htm")
add("blsdata.o", "https://download.bls.gov/pub/time.series/cu/cu.data.0.Current")
add("bea.v", "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics")
add("ecb.o", "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip")
add("wbi.m", W + "IDN/indicator/FP.CPI.TOTL.ZG?format=json")
add("wb2.x", W + "ID/indicator/FP.CPI.TOTL.ZG?format=json&per_page=100")
series = {
    "CPI": "SA0",
    "core": "SA0L1E",
    "energy": "SA0E",
    "food": "SAF1",
    "fuel": "SETB01",
}
cross = {
    "oil": "DCOILWTICO.a",
    "brent": "DCOILBRENTEU.a",
    "gas": "gasb.o",
    "ng": "fredng.m",
    "CPI": "CPIAUCNS.a",
    "core": "CPILFENS.a",
    "energy": "CPIENGNS.a",
    "food": "blsfood.x",
    "fuel": "CUUR0000SETB01.a",
    "yield": "DGS10.a",
}
for k, v in cross.items():
    add(
        v,
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
        + dict(gas="GASREGW", food="CPIUFDNS", ng="DHHNGSP").get(k, v.split(".")[0]),
    )


def yearfiles(y):
    return [
        f"cal{y%100:02}." + ("m" if y >= 2026 else "x"),
        f"eu{y}.z",
        f"t{y}.v",
        f"r{y}.v",
    ]


for y in range(2017, today.year + 2):
    cal, eu, tre, ret = yearfiles(y)
    add(cal, B + f"schedule/{y}/home.htm")
    if y > today.year:
        break
    add(
        eu,
        f"https://www.ecb.europa.eu/press/govcdec/mopo/{y}/html/index_include.en.html",
    )
    add(
        tre,
        f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv",
    )
    if y >= 2021:
        add(
            ret,
            f"https://www.census.gov/economic-indicators/calendar-listview-{y}.html",
        )
    if y <= 2020:
        add(f"f{y}.v", F + f"fomchistorical{y}.htm")
gold = os.environ.get("CAL_NBP") == "1"
if gold:
    for y in range(2017, today.year + 1):
        end = min(D(y, 12, 31), today - dt.timedelta(days=2))
        if end.year == y:
            add(f"nbp{y}.m", f"https://api.nbp.pl/api/cenyzlota/{y}-01-01/{end}/")


def load(f):
    # Annual files are frozen only after the next January.
    old = re.search(r"^(?:cal|eu|t|r|f|nbp)(?:20)?(\d\d)\.", f)
    if old and int(old[1]) + 2000 < today.year - 1 and (base / f).exists():
        return
    try:
        if not offline and urlsplit(sources[f]).hostname.endswith(".bls.gov"):
            with bls_lock:
                time.sleep(1)
                fetch(f)
        else:
            fetch(f)
    except Exception:
        if f != yearfiles(today.year + 1)[0] or (base / f).exists():
            raise


def read(f):
    return (base / f).read_text(errors="replace")


def toiso(t):
    return dt.datetime.strptime(t, "%Y%m%d").date().isoformat()


def valid(d):
    return "2017-01-01" <= d <= today.isoformat()


def schedule():
    events = {}
    pending = {}
    mismatches = []

    def put(k, d, tm=""):
        D.fromisoformat(d)
        if valid(d):
            events.setdefault(k, {})[d] = tm

    for y in range(2017, today.year + 2):
        cal, eu, tre, ret = yearfiles(y)
        if (base / cal).exists():
            for d, tm, n in re.findall(
                r'date-cell"><p>([^<]+)</p></td>\s*<td class="time-cell"><p>([^<]+)</p></td>\s*<td class="desc-cell"><p><strong>([^<]+)',
                read(cal),
            ):
                k = names.get(n.split(" (")[0])
                if not k or not re.fullmatch(r"\d{1,2}:\d\d [AP]M", tm):
                    continue
                z = dt.datetime.strptime(
                    d + " " + tm, "%A, %B %d, %Y %I:%M %p"
                ).replace(tzinfo=ZoneInfo("America/New_York"))
                pending[k, z.date().isoformat()] = z.astimezone(
                    dt.timezone.utc
                ).isoformat()
        if y > today.year:
            break
        for d in re.findall(
            r'isoDate="([0-9-]+)"[^\n]*?>Monetary policy decisions</a>', read(eu)
        ):
            put("ECB", d)
        if y >= 2021:
            for d, txt in re.findall(
                r'Advance Monthly Sales for Retail and Food Services</a></td>\s*<td sorttable_customkey="(\d{8})\d+">([^<]+)',
                read(ret),
            ):
                check(
                    dt.datetime.strptime(txt.strip(), "%B %d, %Y").date().isoformat()
                    == toiso(d),
                    "Retail date mismatch",
                )
                put("Retail", toiso(d))
        if y <= 2020:
            for d in re.findall(
                r'pressreleases/monetary(\d{8})a.htm">Statement', read(f"f{y}.v")
            ):
                put("FOMC", toiso(d))
    for k, f in archive.items():
        for t in set(re.findall("archives/" + slugs[k] + r"_(\d{8})\.htm", read(f))):
            d = toiso(t[4:] + t[:4])
            if not valid(d):
                continue
            tm = pending.pop((k, d), "")
            if not tm:
                mismatches.append((k, d))
            put(k, d, tm)
    for t in re.findall('pressreleases/monetary(\\d{8})a.htm">HTML', read("fed.a")):
        put("FOMC", toiso(t))
    refs = {}
    for stamp, ref in re.findall(
        r'archives/cpi_(\d{8})\.htm">([a-zA-Z]+ \d{4}) Consumer', read("arccpi.a")
    ):
        d = toiso(stamp[4:] + stamp[:4])
        if valid(d):
            refs[d] = dt.datetime.strptime(ref, "%B %Y").date().isoformat()
    current = read("current.x")
    rel = re.search(r"embargoed until.{0,100}?, (\w+ \d+, \d{4})", current, re.S)
    ref = re.search(r"CONSUMER PRICE INDEX - ([A-Z]+ \d{4})", current)
    if rel and ref:
        d = dt.datetime.strptime(rel[1], "%B %d, %Y").date().isoformat()
        if valid(d) and ("CPI", d) in pending:
            refs[d] = dt.datetime.strptime(ref[1], "%B %Y").date().isoformat()
            put("CPI", d, pending.pop(("CPI", d)))
    check(len(refs) >= 110, "Missing CPI periods")
    for t in re.findall(r"wpsr_(20\d\d_\d\d_\d\d)\.php", read("eia.a")):
        put("EIA", t.replace("_", "-"))
    for block in read("bea.v").replace("\n ", "").split("BEGIN:VEVENT")[1:]:
        for k, n in [
            ("Trade", "U.S. International Trade in Goods and Services"),
            ("GDP", "Gross Domestic Product"),
            ("PCE", "Personal Income and Outlays"),
        ]:
            if (
                "SUMMARY:" + n + "\\," in block
                or k == "GDP"
                and "SUMMARY:GDP (" in block
            ):
                m = re.search(r"DTSTART.*?:(\d{8})T(\d{6})Z", block)
                if m:
                    d = toiso(m[1])
                    if d < today.isoformat():
                        put(k, d)
                    else:
                        pending[k, d] = (
                            dt.datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S")
                            .replace(tzinfo=dt.timezone.utc)
                            .isoformat()
                        )
    print(
        "Archive counts",
        {k: len(v) for k, v in events.items()},
        "single source BLS",
        len(mismatches),
        mismatches[:6],
    )
    check(len(mismatches) == 0, "BLS date mismatch")
    check(
        len(events) == 14
        and min(map(len, events.values())) >= 18
        and len(events["CPI"]) >= 110,
        "Calendar coverage",
    )
    future = sorted(
        [d, k, t] for (k, d), t in pending.items() if d >= today.isoformat()
    )
    check(len(future) >= 5, "Upcoming events unavailable")
    return {k: sorted(v) for k, v in events.items()}, future, refs


def agree(k, x, y):
    common = x.keys() & y.keys()
    bad = {d for d in common if abs(x[d] - y[d]) > 1e-6}
    print(k, len(x), len(y), len(common), len(bad))
    check(
        len(common) > 0.93 * len(x) and len(common) > 60 and not bad,
        "Mismatch " + k + " " + str(sorted(bad)[:3]),
    )
    return {d: x[d] for d in sorted(common)}


def period(d):
    return "2016-01-01" <= d <= today.isoformat()


def collect():
    events, future, refs = schedule()
    prices = {}
    monthly = {k: {} for k in series}
    weekly = {}
    for k in ["oil", "brent", "ng", "gas", "stocks"]:
        book = xlrd.open_workbook(str(base / (k + (".m" if k == "ng" else ".a"))))
        sh = book.sheet_by_index(1)
        x = {
            xlrd.xldate_as_datetime(a, book.datemode).date().isoformat(): b
            for a, b in zip(sh.col_values(0, 3), sh.col_values(1, 3))
            if type(a) == float and type(b) == float
        }
        (weekly if k in ("gas", "stocks") else prices)[k] = {
            d: v for d, v in x.items() if period(d)
        }
    prices["yield"] = {}
    for y in range(2017, today.year + 1):
        for r in csv.DictReader(read(f"t{y}.v").splitlines()):
            if r["10 Yr"] not in ("", "N/A"):
                prices["yield"][
                    dt.datetime.strptime(r["Date"], "%m/%d/%Y").date().isoformat()
                ] = float(r["10 Yr"])
    codes = {"CUUR0000" + v: k for k, v in series.items()}
    with (base / "blsdata.o").open() as f:
        for line in f:
            if line[:16].strip() not in codes:
                continue
            i, y, m, v, *rest = line.split()
            if y >= "2016" and m < "M13" and v != "-":
                monthly[codes[i]][y + "-" + m[1:] + "-01"] = float(v)
    for k, f in cross.items():
        rows = list(csv.reader(read(f).splitlines()))
        check(rows[0][0] == "observation_date", k)
        ref = {d: float(v) for d, v in rows[1:] if v and period(d)}
        obj = prices if k in prices else monthly if k in monthly else weekly
        obj[k] = agree(k, obj[k], ref)
    with zipfile.ZipFile(base / "ecb.o") as z:
        rows = list(csv.DictReader(z.read("eurofxref-hist.csv").decode().splitlines()))
        for key in ["USD", "IDR"]:
            prices["EUR" + key] = {
                r["Date"]: float(r[key])
                for r in rows
                if period(r["Date"]) and r[key] not in ("", "N/A")
            }

    def wb(f):
        return {
            v["date"]: v["value"]
            for v in json.loads(read(f))[1]
            if v["countryiso3code"] == "IDN"
            and v["date"] >= "2017"
            and v["value"] is not None
        }

    indonesia = wb("wbi.m")
    check(len(indonesia) >= 8 and indonesia == wb("wb2.x"), "WB mismatch")
    if gold:
        prices["NBP"] = {
            r["data"]: r["cena"]
            for f in sources
            if f.startswith("nbp")
            for r in json.loads(read(f))
        }
    for k, x in {**prices, **monthly, **weekly}.items():
        check(len(x) > 90 and all(math.isfinite(v) for v in x.values()), k)
        check(
            (today - D.fromisoformat(max(x))).days < (100 if k in monthly else 26),
            "Stale " + k,
        )
    return dict(
        refs=refs,
        schema=1,
        asof=today.isoformat(),
        events=events,
        upcoming=future,
        prices=prices,
        monthly=monthly,
        weekly=weekly,
        indonesia=indonesia,
    )


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        tasks = {pool.submit(load, f): f for f in sources}
        failures = []
        for task in concurrent.futures.as_completed(tasks):
            if task.exception() is not None:
                failures.append(tasks[task])
                print("Unavailable", sources[tasks[task]], flush=True)
        check(not failures, "Unavailable sources: " + ", ".join(sorted(failures)))
    payload = collect()
    (base / "snapshot.json").write_text(
        json.dumps(payload, separators=(",", ":"), sort_keys=True, allow_nan=False)
    )
