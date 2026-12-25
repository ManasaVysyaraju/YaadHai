import { useEffect, useState } from "react";
import PeopleScreen from "./screens/PeopleScreen.jsx";
import AddPersonScreen from "./screens/AddPersonScreen.jsx";
import PersonScreen from "./screens/PersonScreen.jsx";

// Tiny hash router: #/  #/add  #/person/3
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

export default function App() {
  const route = useRoute();
  const personMatch = route.match(/^\/person\/(\d+)$/);

  let screen;
  if (route === "/add") screen = <AddPersonScreen />;
  else if (personMatch) screen = <PersonScreen personId={Number(personMatch[1])} />;
  else screen = <PeopleScreen />;

  return (
    <div className="app">
      <header className="topbar">
        <a href="#/" className="brand">
          <span className="brand-mark" aria-hidden="true">
            ✦
          </span>
          Yaad Hai?
        </a>
      </header>
      <main key={route} className="screen">
        {screen}
      </main>
    </div>
  );
}
