// Copia de recuperación de la pestaña. No contiene archivos ni credenciales.
export class EditorDraftStore {
  constructor({ storage, userId, documentId = null, edition = 0, now = Date.now }) {
    this.storage = storage;
    this.userId = userId;
    this.documentId = documentId || null;
    this.edition = edition;
    this.now = now;
    this.key = `cm-editor-recovery:v1:${userId}:${documentId || 'nuevo'}`;
  }

  save(snapshot) {
    try {
      if (!this.userId || !this.storage) return false;
      const serialized = JSON.stringify({ schema: 1, userId: this.userId,
        documentId: this.documentId, edition: this.edition, at: this.now(), snapshot });
      if (serialized.length > 2 * 1024 * 1024) return false;
      this.storage.setItem(this.key, serialized);
      return true;
    } catch { return false; }
  }

  read() {
    try {
      const data = JSON.parse(this.storage?.getItem(this.key) || 'null');
      if (!data || data.schema !== 1 || data.userId !== this.userId || data.documentId !== this.documentId
        || data.edition !== this.edition || !Number.isFinite(data.at)
        || this.now() < data.at || this.now() - data.at > 12 * 3600000) return null;
      const s = data.snapshot;
      if (!s || !['TDR', 'EETT'].includes(s.tipo) || !s.values || typeof s.values !== 'object'
        || Array.isArray(s.values) || !Number.isInteger(s.step) || s.step < 0 || s.step > 4) return null;
      return s;
    } catch { return null; }
  }

  discard() {
    try { this.storage?.removeItem(this.key); return true; } catch { return false; }
  }
}

export async function verifyEditorSession(userId, fetcher = globalThis.fetch) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetcher('/sesion/renovar', { credentials: 'same-origin', cache: 'no-store',
      headers: { Accept: 'application/json' }, signal: controller.signal });
    if (response.status === 401 || response.status === 403) {
      throw new Error('Su sesión venció. Inicie sesión en otra pestaña con la misma cuenta y vuelva a guardar aquí, sin recargar.');
    }
    if (!response.ok) throw new Error('No se pudo comprobar la sesión. Conserve esta página y vuelva a intentar.');
    const state = await response.json();
    if (state.usuario !== userId) throw new Error('Inició otra cuenta. Vuelva a entrar con la cuenta que abrió este documento.');
    return state;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('La conexión está tardando. Su contenido sigue en el editor; vuelva a intentar.');
    if (error instanceof TypeError) throw new Error('No se pudo conectar. Conserve esta página y vuelva a intentar guardar.');
    throw error;
  } finally { clearTimeout(timeout); }
}
