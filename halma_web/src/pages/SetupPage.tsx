import { useMutation } from "@tanstack/react-query";
import { type FormEvent, type ReactNode, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { Board } from "../board/Board";
import { startingPosition } from "../board/start";
import { cornersFor, type Settings } from "../game/seats";
import { startGame } from "../game/startGame";
import { capitalize, useStrategies } from "../game/strategies";
import { TopBar } from "./TopBar";
import { OnlyHere } from "./WaitingRoom";
import { Wordmark } from "./Wordmark";

const FIRST_GAME: Settings = { opponents: 1, invited: 0, size: 8, seat: 1 };

export function SetupPage() {
  const navigate = useNavigate();
  const lastGame = useLocation().state as Partial<Settings> | null;
  const [settings, setSettings] = useState<Settings>({ ...FIRST_GAME, ...lastGame });
  const start = useMutation({
    mutationFn: startGame,
    onSuccess: (id) => navigate(`/games/${id}`),
  });

  const { opponents, seat } = settings;
  // More than two players need the 16 board
  const size = opponents === 1 ? settings.size : 16;
  const invited = Math.min(settings.invited, opponents) as Settings["invited"];
  const strategies = useStrategies();
  const strategy = strategies.find(({ id }) => id === settings.strategy) ?? strategies[0];
  const level = strategy?.levels.find((each) => each === settings.level) ?? strategy?.default_level;
  const chosen: Settings = { ...settings, size, invited, strategy: strategy?.id, level };

  function chooseOpponents(next: Settings["opponents"]) {
    const corner = cornersFor(opponents)[seat - 1]!;
    const sameCorner = cornersFor(next).indexOf(corner) + 1;
    setSettings({ ...settings, opponents: next, seat: sameCorner || 1 });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    start.mutate(chosen);
  }

  return (
    <div className="setup-page">
      <title>Halma</title>
      <TopBar withName={false} />
      <main className="setup">
        <div className="intro">
          <h1>
            <Wordmark />
          </h1>
          <p className="lead">
            Step to the next square, or leap over pieces, yours or theirs. Be the first to fill the
            opposite corner.
          </p>
          <form onSubmit={submit}>
            <Choice
              legend="Opponents"
              options={([1, 2, 3] as const).map((value) => ({ value, label: String(value) }))}
              value={opponents}
              onChange={chooseOpponents}
            />
            <Choice
              legend="Friends to invite"
              options={([0, 1, 2, 3] as const).map((value) => ({
                value,
                label: value === 0 ? "None" : String(value),
                disabled: value > opponents,
              }))}
              value={invited}
              onChange={(value) => setSettings({ ...settings, invited: value })}
              note={
                invited > 0 && (
                  <>
                    You get a link to send them. <OnlyHere />
                  </>
                )
              }
            />
            {strategy && level && invited < opponents && (
              <>
                <Choice
                  legend="How the computer plays"
                  options={strategies.map(({ id, title }) => ({ value: id, label: title }))}
                  value={strategy.id}
                  onChange={(id) => setSettings({ ...settings, strategy: id })}
                  note={strategy.description}
                />
                <Choice
                  legend="Level"
                  options={strategy.levels.map((each) => ({
                    value: each,
                    label: capitalize(each),
                  }))}
                  value={level}
                  onChange={(each) => setSettings({ ...settings, level: each })}
                />
              </>
            )}
            <Choice
              legend="Board"
              options={([8, 10, 16] as const).map((value) => ({
                value,
                label: `${value} × ${value}`,
                disabled: opponents > 1 && value !== 16,
              }))}
              value={size}
              onChange={(value) => setSettings({ ...settings, size: value })}
              note={opponents > 1 && "Two or three opponents need the largest board."}
            />
            <Choice
              legend="Your corner"
              options={cornersFor(opponents).map((label, index) => ({ value: index + 1, label }))}
              value={seat}
              onChange={(value) => setSettings({ ...settings, seat: value })}
            />
            <button className="primary" disabled={start.isPending || start.isSuccess}>
              {invited > 0 ? "Create game" : "Start game"}
            </button>
            {start.error && <p role="alert">{start.error.message}</p>}
          </form>
        </div>
        <div className="board-frame">
          <Board
            size={size}
            players={startingPosition(chosen)}
            yourSeat={seat}
            label="Starting position"
          />
        </div>
      </main>
    </div>
  );
}

function Choice<T extends number | string>(props: {
  legend: string;
  options: { value: T; label: string; disabled?: boolean }[];
  value: T;
  onChange: (value: T) => void;
  note?: ReactNode;
}) {
  return (
    <fieldset className="choice">
      <legend>{props.legend}</legend>
      <div className="options">
        {props.options.map(({ value, label, disabled }) => (
          <label key={value}>
            <input
              type="radio"
              name={props.legend}
              checked={value === props.value}
              disabled={disabled}
              onChange={() => props.onChange(value)}
            />
            <span>{label}</span>
          </label>
        ))}
      </div>
      {props.note && <p className="note">{props.note}</p>}
    </fieldset>
  );
}
