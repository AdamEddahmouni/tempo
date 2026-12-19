/** A page that fails to draw says so and leaves the rest of the app usable. */
import { AlertOctagon, RotateCcw } from 'lucide-react';
import { Component, type ReactNode } from 'react';

export class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div
        role="alert"
        className="sheet max-w-2xl border-block-border border-l-4 border-l-block-solid bg-block-bg/40 p-6"
      >
        <div className="flex items-start gap-3">
          <AlertOctagon className="mt-1 size-6 shrink-0 text-block" aria-hidden="true" />
          <div>
            <h1>This page could not be shown</h1>
            <p className="mt-2 text-ink">{this.state.error.message}</p>
            <p className="mt-1 text-meta text-muted">Nothing was sent or changed.</p>
            <button type="button" className="btn mt-4" onClick={() => this.setState({ error: null })}>
              <RotateCcw className="size-4" aria-hidden="true" /> Try again
            </button>
          </div>
        </div>
      </div>
    );
  }
}
