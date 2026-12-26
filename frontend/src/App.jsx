import { useEffect, useState } from "react";
import HomeScreen from "./screens/HomeScreen.jsx";
import MomentsScreen from "./screens/MomentsScreen.jsx";
import CalendarScreen from "./screens/CalendarScreen.jsx";
import AddPersonScreen from "./screens/AddPersonScreen.jsx";
import PersonScreen from "./screens/PersonScreen.jsx";
import { Icon } from "./icons.jsx";

// Tiny hash router: #/  #/moments  #/calendar  #/add  #/person/3
function useRoute() {
  const [hash, setHash] = useState(window.location.hash || "#/");
  useEffect(() => {
    const onChange = () => {
      setHash(window.location.hash || "#/");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return hash.replace(/^#/, "");
}

const TABS = [
  { path: "/", label: "Home", icon: "home" },
  { path: "/moments", label: "Moments", icon: "moments" },
  { path: "/calendar", label: "Calendar", icon: "calendar" },
];

export default function App() {
  const route = useRoute();
  const personMatch = route.match(/^\/person\/(\d+)$/);

  let screen;
  let tab = "/";
  if (route === "/add") screen = <AddPersonScreen />;
  else if (personMatch) screen = <PersonScreen personId={Number(personMatch[1])} />;
  else if (route === "/moments" || route === "/calendar") {
    screen = route === "/moments" ? <MomentsScreen /> : <CalendarScreen />;
    tab = route;
  } else screen = <HomeScreen />;

  return (
    <div className="app">
      <main key={route} className="screen">
        {screen}
      </main>
      <nav className="tabs" aria-label="Main">
        <a className="brand" href="#/">
          Yaad Hai?
        </a>
        {TABS.map((t) => (
          <a key={t.path} href={`#${t.path}`} aria-current={tab === t.path ? "page" : undefined}>
            <Icon name={t.icon} />
            {t.label}
          </a>
        ))}
      </nav>
    </div>
  );
}
