const root = ReactDOM.createRoot(document.getElementById("root"));

function App() {
  return React.createElement("img", {
    id: "card",
    src: "/card-front.jpg",
    alt: "Card front",
  });
}

root.render(React.createElement(App));
