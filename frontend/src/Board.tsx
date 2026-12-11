import { FormEvent, ReactNode, useEffect, useState } from "react";
import { api, requestKey } from "./api";

type BoardCard = {
  id: number;
  title: string;
  detail: string;
  column: "todo" | "doing" | "done";
  position: number;
  assignee_id: number | null;
  assignee_name: string;
  can_delete: boolean;
};

type Person = { id: number; name: string };

const columns: { id: BoardCard["column"]; title: string }[] = [
  { id: "todo", title: "Do zrobienia" },
  { id: "doing", title: "W trakcie" },
  { id: "done", title: "Zrobione" },
];

export default function TaskBoard() {
  const [cards, setCards] = useState<BoardCard[]>([]);
  const [people, setPeople] = useState<Person[]>([]);
  const [title, setTitle] = useState("");
  const [detail, setDetail] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    const data = await api<{ cards: BoardCard[]; people: Person[] }>("board/");
    setCards(data.cards);
    setPeople(data.people);
  }

  useEffect(() => {
    void load().catch((reason: unknown) =>
      setError(reason instanceof Error ? reason.message : "Nie udało się wczytać tablicy."),
    );
  }, []);

  async function run(path: string, data: unknown) {
    setBusy(true);
    setError("");
    try {
      await api(path, data, requestKey());
      await load();
    } catch (reason: unknown) {
      setError(reason instanceof Error ? reason.message : "Nie udało się zapisać.");
    } finally {
      setBusy(false);
    }
  }

  function add(event: FormEvent) {
    event.preventDefault();
    void run("board/create/", {
      title,
      detail,
      assignee_id: assigneeId ? Number(assigneeId) : null,
    }).then(() => {
      setTitle("");
      setDetail("");
      setAssigneeId("");
    });
  }

  function move(id: number, column: BoardCard["column"], index: number) {
    const columnCards = cards.filter((card) => card.column === column);
    const from = columnCards.findIndex((card) => card.id === id);
    const place = from >= 0 && from < index ? index - 1 : index;
    void run(`board/${id}/move/`, { column, index: place });
  }

  return (
    <section className="board-page">
      <form className="panel board-form" onSubmit={add}>
        <FieldLike label="Zadanie">
          <input
            required
            value={title}
            maxLength={160}
            placeholder="Co jest do zrobienia?"
            onChange={(event) => setTitle(event.target.value)}
          />
        </FieldLike>
        <FieldLike label="Opis">
          <input
            value={detail}
            maxLength={4000}
            placeholder="Szczegóły, opcjonalnie"
            onChange={(event) => setDetail(event.target.value)}
          />
        </FieldLike>
        <FieldLike label="Osoba">
          <select
            value={assigneeId}
            onChange={(event) => setAssigneeId(event.target.value)}
          >
            <option value="">Nieprzypisane</option>
            {people.map((person) => (
              <option key={person.id} value={person.id}>
                {person.name}
              </option>
            ))}
          </select>
        </FieldLike>
        <button className="primary" type="submit" disabled={busy}>
          Dodaj zadanie
        </button>
      </form>
      {error && <p className="form-error">{error}</p>}
      <div className="board">
        {columns.map((column) => {
          const columnCards = cards.filter((card) => card.column === column.id);
          return (
            <div
              className="board-column panel"
              key={column.id}
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                const id = Number(event.dataTransfer.getData("text/plain"));
                if (id) move(id, column.id, columnCards.length);
              }}
            >
              <header>
                <h2>{column.title}</h2>
                <b>{columnCards.length}</b>
              </header>
              {columnCards.map((card, index) => (
                <article
                  className="board-card"
                  key={card.id}
                  draggable
                  onDragStart={(event) =>
                    event.dataTransfer.setData("text/plain", String(card.id))
                  }
                  onDragOver={(event) => event.preventDefault()}
                  onDrop={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    const id = Number(event.dataTransfer.getData("text/plain"));
                    if (id && id !== card.id) move(id, column.id, index);
                  }}
                >
                  <strong>{card.title}</strong>
                  {card.detail && <p>{card.detail}</p>}
                  <label>
                    Osoba
                    <select
                      value={card.assignee_id || ""}
                      disabled={busy}
                      onChange={(event) =>
                        void run(`board/${card.id}/save/`, {
                          title: card.title,
                          detail: card.detail,
                          assignee_id: event.target.value
                            ? Number(event.target.value)
                            : null,
                        })
                      }
                    >
                      <option value="">Nieprzypisane</option>
                      {people.map((person) => (
                        <option key={person.id} value={person.id}>
                          {person.name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {card.can_delete && (
                    <button
                      type="button"
                      className="text-button"
                      disabled={busy}
                      onClick={() => void run(`board/${card.id}/delete/`, {})}
                    >
                      Usuń
                    </button>
                  )}
                </article>
              ))}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function FieldLike({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
