import {useEffect, useRef, useState, type FormEvent} from "react";
import {createPortal} from "react-dom";
import {createRoot} from "react-dom/client";
import {CloudSun, Download, LocateFixed} from "lucide-react";
import {labels, type Language} from "./labels";
import "../../web/speech.js";
import "../../web/styles.css";
import "../../web/theme.css";
import "./shell.css";

type ShellState = {language: Language; weather: HTMLElement | null; install: HTMLElement | null};
type Forecast = {
  place: string | null;
  source: string;
  current: {temperature: number; humidity: number; wind: number; time: string};
  forecast: {date: string; temp: number; chance: number | null; rain: number}[];
};
type InstallEvent = Event & {prompt(): Promise<void>};

const OPEN_METEO = "https://api.open-meteo.com/v1/forecast";
const GEOCODE = "https://geocoding-api.open-meteo.com/v1/search";

// The server can be rate limited by a free weather API on shared hosting.
// The farmer's own connection usually still works, so ask Open-Meteo directly.
async function browserForecast(query: Record<string, string>, language: Language, signal: AbortSignal): Promise<Forecast> {
  let {latitude, longitude} = query;
  let place: string | null = null;
  if (!latitude) {
    const geo = await fetch(`${GEOCODE}?${new URLSearchParams({name: query.place, count: "1", language, countryCode: "IN"})}`, {signal});
    const match = (await geo.json())?.results?.[0];
    if (!match) throw new Error("Unknown place");
    ({latitude, longitude} = {latitude: String(match.latitude), longitude: String(match.longitude)});
    place = [match.name, match.admin1].filter(Boolean).join(", ");
  }
  const res = await fetch(`${OPEN_METEO}?${new URLSearchParams({
    latitude, longitude, timezone: "Asia/Kolkata", forecast_days: "3",
    current: "temperature_2m,relative_humidity_2m,wind_speed_10m",
    daily: "temperature_2m_max,precipitation_probability_max,precipitation_sum",
  })}`, {signal});
  if (!res.ok) throw new Error("Unavailable");
  const {current, daily} = await res.json();
  return {
    place, source: "https://open-meteo.com/",
    current: {temperature: current.temperature_2m, humidity: current.relative_humidity_2m,
      wind: current.wind_speed_10m, time: current.time},
    forecast: daily.time.map((date: string, i: number) => ({date, temp: daily.temperature_2m_max[i],
      chance: daily.precipitation_probability_max[i], rain: daily.precipitation_sum[i]})),
  };
}

function sourceName(url: string) {
  return url.includes("met.no") ? "MET Norway" : "Open-Meteo";
}

function Weather({language}: {language: Language}) {
  const copy = labels[language];
  const [place, setPlace] = useState("");
  const [forecast, setForecast] = useState<Forecast>();
  const [error, setError] = useState<"weatherError" | "locationError">();
  const [busy, setBusy] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      controller.current?.abort();
    };
  }, []);

  async function load(query: Record<string, string>) {
    controller.current?.abort();
    const active = new AbortController();
    controller.current = active;
    setBusy(true);
    setError(undefined);
    setForecast(undefined);
    try {
      let result: Forecast;
      try {
        const res = await fetch(`/api/weather?${new URLSearchParams({...query, language})}`, {signal: active.signal});
        if (!res.ok) throw new Error("Unavailable");
        result = await res.json();
      } catch (error) {
        if (active.signal.aborted) throw error;
        result = await browserForecast(query, language, active.signal);
      }
      if (!active.signal.aborted) setForecast(result);
    } catch {
      if (!active.signal.aborted) setError("weatherError");
    } finally {
      if (controller.current === active) setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (place.trim()) void load({place: place.trim()});
  }

  function locate() {
    if (!navigator.geolocation) {
      setError("locationError");
      return;
    }
    setBusy(true);
    setError(undefined);
    navigator.geolocation.getCurrentPosition(({coords}) => {
      if (!mounted.current) return;
      void load({latitude: coords.latitude.toFixed(3), longitude: coords.longitude.toFixed(3)});
    }, () => {
      if (!mounted.current) return;
      setBusy(false);
      setError("locationError");
    }, {timeout: 8000, maximumAge: 300_000});
  }

  return <section className="card farm-weather" aria-labelledby="farm-weather-title">
    <h2 className="flex items-center gap-2" id="farm-weather-title"><CloudSun size={23} aria-hidden/> {copy.weather}</h2>
    <div className="weather-actions">
      <button type="button" className="soft" onClick={locate} disabled={busy}>
        <LocateFixed size={17} aria-hidden/> {copy.locate}
      </button>
      <form onSubmit={submit}>
        <input aria-label={copy.location} placeholder={copy.location} value={place}
          onChange={event => setPlace(event.target.value)} maxLength={90} required/>
        <button className="soft" disabled={busy}>{copy.lookup}</button>
      </form>
    </div>
    {busy && <p role="status">{copy.loading}</p>}
    {error && <p className="voice-error" role="alert">{copy[error]}</p>}
    {forecast && <div className="weather-results" aria-live="polite">
      <p><strong>{forecast.place || copy.nearby} · {forecast.current.temperature} °C</strong></p>
      <p>{copy.humidity} {forecast.current.humidity}% · {copy.wind} {forecast.current.wind} km/h</p>
      <ul>{forecast.forecast.map(day => <li key={day.date}>
        <time dateTime={day.date}>{new Intl.DateTimeFormat(language, {weekday: "short", day: "numeric", month: "short", timeZone: "UTC"}).format(new Date(day.date))}</time>
        <span>{day.temp} °C</span><span>{day.chance == null ? `${copy.rainAmount} ${day.rain} mm` : `${copy.rain} ${day.chance}% · ${day.rain} mm`}</span>
      </li>)}</ul>
      <p>{(forecast.forecast[0]?.chance ?? 0) >= 50 || (forecast.forecast[0]?.rain ?? 0) >= 2 ? copy.rainTip : copy.dryTip}</p>
      <a href={forecast.source} target="_blank" rel="noreferrer">{sourceName(forecast.source)}</a>
    </div>}
  </section>;
}

function App() {
  const [state, setState] = useState<ShellState>({language: "en", weather: null, install: null});
  const [install, setInstall] = useState<InstallEvent>();
  const copy = labels[state.language];

  useEffect(() => {
    const update = (event: Event) => setState((event as CustomEvent<ShellState>).detail);
    const offered = (event: Event) => {
      event.preventDefault();
      setInstall(event as InstallEvent);
    };
    const installed = () => setInstall(undefined);
    window.addEventListener("kisan:render", update);
    window.addEventListener("beforeinstallprompt", offered);
    window.addEventListener("appinstalled", installed);
    void import("../../web/main.js");
    if (import.meta.env.PROD && "serviceWorker" in navigator) {
      void navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    return () => {
      window.removeEventListener("kisan:render", update);
      window.removeEventListener("beforeinstallprompt", offered);
      window.removeEventListener("appinstalled", installed);
    };
  }, []);

  return <>
    <div id="app" data-shell="react"/>
    {state.weather && createPortal(<Weather language={state.language}/>, state.weather)}
    {install && state.install && createPortal(<button type="button" className="soft install-app" onClick={() => {
      void install.prompt().finally(() => setInstall(undefined));
    }}><Download size={17} aria-hidden/> {copy.install}</button>, state.install)}
  </>;
}

const shell = document.getElementById("shell");
if (shell) createRoot(shell).render(<App/>);
