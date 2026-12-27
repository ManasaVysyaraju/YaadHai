import { useEffect, useRef, useState } from "react";
import HomeScreen from "./screens/HomeScreen.jsx";
import MomentsScreen from "./screens/MomentsScreen.jsx";
import CalendarScreen from "./screens/CalendarScreen.jsx";
import ChatScreen from "./screens/ChatScreen.jsx";
import AddPersonScreen from "./screens/AddPersonScreen.jsx";
import PersonScreen from "./screens/PersonScreen.jsx";
import CallCardScreen from "./screens/CallCardScreen.jsx";
import SampleCallScreen from "./screens/SampleCallScreen.jsx";
import DemoBar, { useDemo } from "./DemoBar.jsx";
import DidYouTalk from "./calling.jsx";
import { Icon } from "./icons.jsx";

// Tiny hash router: #/  #/moments  #/calendar  #/add  #/person/3  #/person/3/note  #/call/3  #/sample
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
  const { day } = useDemo(); // a new demo date reloads the screen
  const [asking, setAsking] = useState(false);
  const [asked, setAsked] = useState(false); // once opened, the chat stays so nothing typed is lost
  const [saves, setSaves] = useState(0); // cards saved in the chat: reload the screen behind it
  const askRef = useRef(null);

  const openChat = () => {
    setAsked(true);
    setAsking(true);
  };
  const closeChat = () => {
    setAsking(false);
    askRef.current?.focus();
  };

  // A link in the chat opens its screen, so step out of the way.
  useEffect(() => setAsking(false), [route]);

  const personMatch = route.match(/^\/person\/(\d+)(\/note)?$/);
  const callMatch = route.match(/^\/call\/(\d+)$/);

  let screen;
  let tab = "/";
  if (route === "/add") screen = <AddPersonScreen />;
  else if (route === "/sample") screen = <SampleCallScreen />;
  else if (personMatch) screen = <PersonScreen personId={Number(personMatch[1])} recordNow={Boolean(personMatch[2])} />;
  else if (callMatch) screen = <CallCardScreen personId={Number(callMatch[1])} />;
  else if (route === "/moments" || route === "/calendar") {
    screen = route === "/moments" ? <MomentsScreen /> : <CalendarScreen />;
    tab = route;
  } else screen = <HomeScreen />;

  return (
    <div className="app">
      <main key={`${route}-${saves}-${day}`} className="screen">
        {screen}
      </main>
      <DidYouTalk />
      <DemoBar locked={Boolean(personMatch) || route === "/add" || route === "/sample"} />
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
      <button ref={askRef} type="button" className="ask-fab" onClick={openChat} aria-label="Ask Yaad Hai?" aria-expanded={asking}>
        <Icon name="chat" size={28} />
      </button>
      {asked && <ChatScreen open={asking} onClose={closeChat} onSaved={() => setSaves((n) => n + 1)} />}
    </div>
  );
}
