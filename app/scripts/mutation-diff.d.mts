// Types for mutation-diff.mjs, so the tests in src/ can import it under `tsc --noEmit`.
export interface MutantCounts {
  [status: string]: number;
}

export interface Summary {
  counts: MutantCounts;
  total: number;
  detected: number;
  score: number | null;
}

export function mutableFiles(changedPaths: string[]): string[];
export function summarise(report: {
  files?: Record<string, { mutants?: Array<{ status: string }> }>;
}): Summary;
export function renderSummary(args: {
  files: string[];
  counts: MutantCounts;
  total: number;
  score: number;
  threshold: number;
}): string;

export function main(options?: {
  exec?: (command: string, args: string[], options?: object) => unknown;
  exists?: (path: string) => boolean;
  read?: (path: string, encoding: string) => string;
  env?: Record<string, string | undefined>;
  out?: (line: string) => void;
  err?: (line: string) => void;
}): number;
