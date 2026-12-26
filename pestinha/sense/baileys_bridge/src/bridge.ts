/**
 * Ultron WhatsApp Baileys Bridge
 *
 * JSON-line protocol on stdio:
 *
 * Input commands (stdin):
 *   {"type":"send","jid":"<jid>","text":"<message>"}
 *   {"type":"disconnect"}
 *
 * Output events (stdout):
 *   {"type":"message","jid":"<jid>","sender":"<sender>","text":"<text>","message_id":"<id>"}
 *   {"type":"status","status":"connected"|"disconnected"}
 *   {"type":"qr","data":"<qr-string>"}
 *   {"type":"error","message":"<description>"}
 */

import makeWASocket, {
  DisconnectReason,
  useMultiFileAuthState,
  WASocket,
} from "@whiskeysockets/baileys";
import * as readline from "readline";
import * as qrcodeTerminal from "qrcode-terminal";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function emit(event: Record<string, unknown>): void {
  process.stdout.write(JSON.stringify(event) + "\n");
}

function parseArgs(): { authDir: string } {
  const args = process.argv.slice(2);
  let authDir = "./auth";
  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--auth-dir" && i + 1 < args.length) {
      authDir = args[i + 1];
      break;
    }
  }
  return { authDir };
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

async function main(): Promise<void> {
  const { authDir } = parseArgs();

  const { state, saveCreds } = await useMultiFileAuthState(authDir);

  let sock: WASocket | null = null;
  // ids do que o próprio Núcleo enviou: no chat "Você" eles voltam como mensagem do dono
  const enviados = new Set<string>();

  function startSocket(): void {
    sock = makeWASocket({
      auth: state,
      printQRInTerminal: false,
    });

    sock.ev.on("creds.update", saveCreds);

    sock.ev.on("connection.update", (update) => {
      const { connection, lastDisconnect, qr } = update;

      if (qr) {
        // QR em ASCII vai junto do evento: o Pestinha mostra no chat sem encoder próprio.
        qrcodeTerminal.generate(qr, { small: true }, (code: string) => {
          process.stderr.write(code + "\n");
          emit({ type: "qr", data: qr, ascii: code });
        });
      }

      if (connection === "close") {
        // Baileys has no DisconnectReason.unknown; a missing code means a
        // transient failure and falls through to the reconnect branch.
        const statusCode: number | undefined = (lastDisconnect?.error as any)
          ?.output?.statusCode;

        if (statusCode === DisconnectReason.loggedOut) {
          emit({ type: "status", status: "disconnected" });
          emit({ type: "error", message: "Logged out from WhatsApp" });
        } else {
          // Attempt reconnect for transient failures.
          emit({ type: "status", status: "disconnected" });
          startSocket();
        }
      } else if (connection === "open") {
        emit({ type: "status", status: "connected" });
        // O número próprio identifica o chat "Você": mensagens para si mesmo
        // chegam com fromMe=true, mas no self-chat elas são comandos do dono.
        const meuNum = ((sock && sock.user && sock.user.id) || "").split("@")[0].split(":")[0];
        emit({ type: "me", jid: meuNum ? meuNum + "@s.whatsapp.net" : "" });
      }
    });

    sock.ev.on("messages.upsert", (m) => {
      // user.id vem "5511:12@s.whatsapp.net"; remoteJid do self-chat é "5511@s.whatsapp.net"
      // o chat "Você" pode vir pelo número ou pelo LID da conta
      const meus = [sock?.user?.id, (sock?.user as any)?.lid]
        .filter(Boolean)
        .map((id) => String(id).split("@")[0].split(":")[0]);
      // "append" é histórico atrasado e eco dos próprios envios — nunca é comando
      if (m.type !== "notify") return;
      for (const msg of m.messages) {
        if (!msg.message || enviados.has(msg.key.id || "")) continue;
        const self_chat = meus.includes((msg.key.remoteJid || "").split("@")[0]);
        if (msg.key.fromMe && !self_chat) continue;
        const text =
          msg.message.conversation ||
          msg.message.extendedTextMessage?.text ||
          "";
        if (!text) continue;

        emit({
          type: "message",
          jid: msg.key.remoteJid || "",
          sender: msg.key.participant || msg.key.remoteJid || "",
          self: self_chat,
          text,
          message_id: msg.key.id || "",
        });
      }
    });
  }

  startSocket();

  // -----------------------------------------------------------------------
  // Stdin command processing
  // -----------------------------------------------------------------------

  const rl = readline.createInterface({ input: process.stdin });

  rl.on("line", async (line: string) => {
    let cmd: Record<string, unknown>;
    try {
      cmd = JSON.parse(line);
    } catch {
      emit({ type: "error", message: "Invalid JSON on stdin" });
      return;
    }

    if (cmd.type === "send" && sock) {
      try {
        const enviada = await sock.sendMessage(cmd.jid as string, { text: cmd.text as string });
        if (enviada?.key?.id) enviados.add(enviada.key.id);
      } catch (err: any) {
        emit({ type: "error", message: `Send failed: ${err.message}` });
      }
    } else if (cmd.type === "disconnect") {
      if (sock) {
        sock.end(undefined);
      }
      emit({ type: "status", status: "disconnected" });
      process.exit(0);
    }
  });

  rl.on("close", () => {
    if (sock) {
      sock.end(undefined);
    }
    process.exit(0);
  });
}

main().catch((err) => {
  emit({ type: "error", message: `Fatal: ${err.message}` });
  process.exit(1);
});
