export function hasSound(ch: string): boolean;
export function soundInfo(ch: string): { id: string; name: string; ipa: string; place: string; manner: string; phonation: string; note: string } | null;
export function mount(container: HTMLElement, ch: string, opts?: { vowels?: boolean; vowel?: string }): () => void;
