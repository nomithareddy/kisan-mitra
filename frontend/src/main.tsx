import {useEffect, useRef, useState, type FormEvent} from "react";
import {createPortal} from "react-dom";
import {createRoot} from "react-dom/client";
import {CloudSun, Download, History, House, LocateFixed, Mic, Settings, Sprout} from "lucide-react";
import {labels, type Language} from "./labels";
import "../../web/speech.js";
import "../../web/styles.css";
import "./shell.css";

type ShellState = {language: Language; view: string; weather: HTMLElement | null};
type Forecast = {
  place: string | null;
  source: string;
  current: {temperature: number; humidity: number; wind: number; time: string};
  forecast: {date: string; temp: number; chance: number; rain: number}[];
};
type InstallEvent = Event & {prompt(): Promise<void>};
const tabs = [
  ["home", "home", House],
  ["doctor", "doctor", Sprout],
  ["ask", "ask", Mic],
  ["history", "history", History],
  ["settings", "language", Settings],
] as const;

function perform(action: string) {
  document.querySelector("#app")?.dispatchEvent(new CustomEvent("kisan:action", {detail: action}));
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
      const res = await fetch(`/api/weather?${new URLSearchParams({...query, language})}`, {signal: active.signal});
      if (!res.ok) throw new Error("Unavailable");
      setForecast(await res.json());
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
        <span>{day.temp} °C</span><span>{copy.rain} {day.chance}% · {day.rain} mm</span>
      </li>)}</ul>
      <p>{forecast.forecast[0]?.chance >= 50 ? copy.rainTip : copy.dryTip}</p>
      <a href={forecast.source} target="_blank" rel="noreferrer">Open-Meteo</a>
    </div>}
  </section>;
}

function App() {
  const [state, setState] = useState<ShellState>({language: "en", view: "home", weather: null});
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
    {install && <button type="button" className="soft install-app" onClick={() => {
      void install.prompt().finally(() => setInstall(undefined));
    }}><Download size={17} aria-hidden/> {copy.install}</button>}
    <nav className="app-tabs" aria-label={copy.nav}>
      {tabs.map(([tab, action, Icon]) => <button key={tab} type="button" className={tab === "ask" ? "tab-ask" : ""}
        onClick={() => perform(action)} aria-current={state.view === tab ? "page" : undefined}>
        <Icon size={21} aria-hidden/><span>{copy[tab]}</span>
      </button>)}
    </nav>
  </>;
}

const shell = document.getElementById("shell");
if (shell) createRoot(shell).render(<App/>);
