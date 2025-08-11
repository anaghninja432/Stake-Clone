import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { Button } from '@mui/material';
import { JSX } from 'react/jsx-runtime';

const API = "http://localhost:8000";

type GameStatus = "idle" | "ongoing" | "won" | "lost" | "cashed_out";
type Grid = string[][];

export default function MinesGame(): JSX.Element {
  const [gameId, setGameId] = useState<string | null>(null);
  const [grid, setGrid] = useState<Grid>([]);
  const [status, setStatus] = useState<GameStatus>("idle");
  const [multiplier, setMultiplier] = useState<number>(1.0);
  const [gridSize, setGridSize] = useState<number>(5);
  const [mineCount, setMineCount] = useState<number>(5);

  const startGame = async () => {
    const res = await axios.post(`${API}/start_game`, {
      grid_size: gridSize,
      mines: mineCount,
    });
    setGameId(res.data.game_id);
    setStatus(res.data.status);
    fetchGrid(res.data.game_id);
  };

  const fetchGrid = async (id: string) => {
    const res = await axios.get(`${API}/grid_display/${id}`);
    setGrid(res.data.grid);
    setStatus(res.data.status);
  };

  const revealTile = async (row: number, col: number) => {
    if (status !== "ongoing" || !gameId) return;
    try {
      const res = await axios.post(`${API}/reveal`, {
        game_id: gameId,
        tile: [row, col],
      });
      setMultiplier(res.data.multiplier);
      setStatus(res.data.status);
      fetchGrid(gameId);
    } catch (e) {
      console.error(e);
    }
  };

  const cashOut = async () => {
    if (status !== "ongoing" || !gameId) return;
    const res = await axios.post(`${API}/cashout`, { game_id: gameId });
    setMultiplier(res.data.multiplier);
    setStatus(res.data.status);
    fetchGrid(gameId);
  };

  return (
    <div className="flex flex-col items-center p-8 bg-gray-100 min-h-screen">
      <h1 className="text-3xl font-bold mb-6 text-blue-700">💣 Stake Mines Clone</h1>
      {status === "idle" && (
        <div className="mb-6 flex space-x-4 bg-white p-4 rounded shadow">
          <label className="text-sm">
            Grid Size:
            <input
              type="number"
              min={2}
              max={10}
              value={gridSize}
              onChange={(e) => setGridSize(Number(e.target.value))}
              className="ml-2 p-1 border rounded w-16"
            />
          </label>
          <label className="text-sm">
            Mines:
            <input
              type="number"
              min={1}
              max={gridSize * gridSize - 1}
              value={mineCount}
              onChange={(e) => setMineCount(Number(e.target.value))}
              className="ml-2 p-1 border rounded w-16"
            />
          </label>
        </div>
      )}
      {status === "idle" ? (
        <Button variant="contained" color="primary" onClick={startGame}>
          Start Game
        </Button>
      ) : (
        <div className="space-y-6 w-full max-w-md">
          <div className="flex flex-col space-y-1">
            {grid.map((row, i) => (
              <div key={`row-${i}`} className="flex justify-center space-x-1">
                {row.map((cell, j) => (
                  <button
                    key={`${i}-${j}`}
                    onClick={() => revealTile(i, j)}
                    disabled={cell !== "?" || status !== "ongoing"}
                    className="w-10 h-10 border rounded text-lg bg-white hover:bg-yellow-100 disabled:opacity-50 shadow"
                  >
                    {cell}
                  </button>
                ))}
              </div>
            ))}
          </div>
          <div className="text-center space-y-2 bg-white p-4 rounded shadow">
            <p className="text-lg font-semibold">Status: <span className="capitalize">{status}</span></p>
            <p className="text-lg">Multiplier: <span className="font-bold">x{multiplier.toFixed(2)}</span></p>
            <Button variant="contained" color="secondary" onClick={cashOut} disabled={status !== "ongoing"}>
              Cash Out
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
