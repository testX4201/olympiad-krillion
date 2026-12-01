import Peer, { type DataConnection } from 'peerjs';
import type { PartyReaction, PartyState } from './party';
import { normalizeRoomCode, peerIdForRoom } from './party';

export type ClientToHostMsg =
  | { type: 'join'; playerId: string; name: string; color: string; badge: string }
  | { type: 'submit'; playerId: string; rawInput: string; elapsedMs: number }
  | { type: 'react'; playerId: string; label: string }
  | { type: 'leave'; playerId: string };

export type HostToClientMsg =
  | { type: 'state'; state: PartyState }
  | { type: 'reaction'; reaction: PartyReaction }
  | { type: 'kicked'; reason: string };

const PEER_CONFIG = {
  config: {
    iceServers: [
      { urls: 'stun:stun.l.google.com:19302' },
      { urls: 'stun:stun1.l.google.com:19302' },
    ],
  },
};

export interface HostCallbacks {
  onReady: (roomCode: string) => void;
  onError: (msg: string) => void;
  onClientMessage: (conn: DataConnection, msg: ClientToHostMsg) => void;
  onClientDisconnect: (peerId: string) => void;
}

export class PartyHostNet {
  private peer: Peer | null = null;
  private conns = new Map<string, DataConnection>();
  readonly roomCode: string;

  constructor(roomCode: string, private cb: HostCallbacks) {
    this.roomCode = normalizeRoomCode(roomCode);
    const id = peerIdForRoom(this.roomCode);
    const peer = new Peer(id, PEER_CONFIG);
    this.peer = peer;

    peer.on('open', () => {
      this.cb.onReady(this.roomCode);
    });

    peer.on('connection', conn => {
      this.conns.set(conn.peer, conn);
      conn.on('data', raw => {
        if (raw && typeof raw === 'object' && 'type' in raw) {
          this.cb.onClientMessage(conn, raw as ClientToHostMsg);
        }
      });
      conn.on('close', () => {
        this.conns.delete(conn.peer);
        this.cb.onClientDisconnect(conn.peer);
      });
      conn.on('error', () => {
        this.conns.delete(conn.peer);
        this.cb.onClientDisconnect(conn.peer);
      });
    });

    peer.on('error', err => {
      const code = (err as { type?: string })?.type;
      if (code === 'unavailable-id') {
        this.cb.onError('Room code already in use — click Host again for a fresh code.');
      } else {
        this.cb.onError(`Connection error (${code || 'network'}): ${err.message || 'Could not open room'}`);
      }
    });
  }

  broadcast(msg: HostToClientMsg) {
    for (const conn of this.conns.values()) {
      if (conn.open) {
        try { conn.send(msg); } catch { /* ignore stale conn */ }
      }
    }
  }

  sendTo(conn: DataConnection, msg: HostToClientMsg) {
    if (conn.open) {
      try { conn.send(msg); } catch { /* ignore */ }
    }
  }

  destroy() {
    for (const conn of this.conns.values()) {
      try { conn.close(); } catch { /* ignore */ }
    }
    this.conns.clear();
    try { this.peer?.destroy(); } catch { /* ignore */ }
    this.peer = null;
  }
}

export interface ClientCallbacks {
  onConnected: () => void;
  onState: (state: PartyState) => void;
  onReaction: (reaction: PartyReaction) => void;
  onError: (msg: string) => void;
  onDisconnect: () => void;
}

export class PartyClientNet {
  private peer: Peer | null = null;
  private conn: DataConnection | null = null;
  private connectedOnce = false;

  constructor(
    roomCode: string,
    private joinPayload: { playerId: string; name: string; color: string; badge: string },
    private cb: ClientCallbacks,
  ) {
    const hostPeerId = peerIdForRoom(roomCode);
    const peer = new Peer(PEER_CONFIG);
    this.peer = peer;

    const timeout = window.setTimeout(() => {
      if (!this.connectedOnce) {
        this.cb.onError(`Could not find room ${normalizeRoomCode(roomCode)} — check the code or ask the host if the room is still open.`);
      }
    }, 10000);

    peer.on('open', () => {
      const conn = peer.connect(hostPeerId, { reliable: true });
      this.conn = conn;
      conn.on('open', () => {
        window.clearTimeout(timeout);
        this.connectedOnce = true;
        this.cb.onConnected();
        this.send({ type: 'join', ...this.joinPayload });
      });
      conn.on('data', raw => {
        if (!raw || typeof raw !== 'object' || !('type' in raw)) return;
        const msg = raw as HostToClientMsg;
        if (msg.type === 'state') this.cb.onState(msg.state);
        else if (msg.type === 'reaction') this.cb.onReaction(msg.reaction);
        else if (msg.type === 'kicked') this.cb.onError(msg.reason);
      });
      conn.on('close', () => {
        window.clearTimeout(timeout);
        this.cb.onDisconnect();
      });
      conn.on('error', err => {
        window.clearTimeout(timeout);
        this.cb.onError(`Lost connection to host: ${err.message || 'network error'}`);
      });
    });

    peer.on('error', err => {
      window.clearTimeout(timeout);
      const code = (err as { type?: string })?.type;
      if (code === 'peer-unavailable') {
        this.cb.onError(`Room ${normalizeRoomCode(roomCode)} not found — make sure the host's tab is open.`);
      } else {
        this.cb.onError(`Connection error (${code || 'network'}): ${err.message || 'Could not join room'}`);
      }
    });
  }

  send(msg: ClientToHostMsg) {
    if (this.conn?.open) {
      try { this.conn.send(msg); } catch { /* ignore */ }
    }
  }

  destroy() {
    try { this.conn?.close(); } catch { /* ignore */ }
    try { this.peer?.destroy(); } catch { /* ignore */ }
    this.conn = null;
    this.peer = null;
  }
}
