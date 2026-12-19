import { useEffect, useRef } from 'react';
import type { DataSource } from '../api/source';
import { brand } from '../brand';
import { Empty } from '../components/AsyncState';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { DealPage } from '../features/deal/DealPage';
import { DecisionPage } from '../features/decision/DecisionPage';
import { LabPage } from '../features/lab/LabPage';
import { OperationsPage } from '../features/operations/OperationsPage';
import { Header } from './Header';
import { paths, useRoute, type Route } from './router';
import { DeskProvider, useDesk } from './store';

export function App({ source }: { source: DataSource }) {
  return (
    <DeskProvider source={source}>
      <Shell />
    </DeskProvider>
  );
}

const titles: Record<Route['page'], string> = {
  operations: 'Operations',
  deal: 'Deal',
  decision: 'Decision',
  lab: 'Intelligence Lab',
  'not-found': 'Not found',
};

function Shell() {
  const route = useRoute();
  const { message, markSeen, changed, setCurrentDeal } = useDesk();
  const main = useRef<HTMLElement>(null);
  const dealId = route.page === 'deal' || route.page === 'decision' ? route.dealId : undefined;
  const view = `${route.page}:${dealId ?? ''}`;
  const event = route.page === 'deal' ? route.event : undefined;
  const firstView = useRef(view);

  useEffect(() => {
    if (dealId) setCurrentDeal(dealId);
  }, [dealId, setCurrentDeal]);

  useEffect(() => {
    document.title = `${titles[route.page]} - ${brand.name}`;
    // Say where we are after navigating. A linked source event takes focus instead.
    if (firstView.current === view) return;
    firstView.current = '';
    if (!event) {
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    }
    // Following a quote on the same page must not steal focus from the event.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [view]);

  // Looking at the decision is what "read" means for a new message.
  useEffect(() => {
    if (route.page === 'decision' && changed.has(route.dealId)) markSeen(route.dealId);
  }, [route, changed, markSeen]);

  return (
    <div className="min-h-dvh flex flex-col">
      <button
        type="button"
        className="btn btn-primary sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50"
        onClick={() => main.current?.focus()}
      >
        Skip to content
      </button>
      <Header route={route} />
      <main
        ref={main}
        tabIndex={-1}
        className="mx-auto w-full max-w-[82rem] flex-1 px-4 pt-7 pb-16 focus:outline-none sm:px-6 lg:px-8"
      >
        <ErrorBoundary key={view}>
          <div key={view} className="view-enter">
            {route.page === 'operations' && <OperationsPage />}
            {route.page === 'deal' && <DealPage key={route.dealId} route={route} />}
            {route.page === 'decision' && <DecisionPage key={route.dealId} dealId={route.dealId} />}
            {route.page === 'lab' && <LabPage />}
            {route.page === 'not-found' && (
              <Empty title="There is no page here">
                <p>
                  <a className="link" href={paths.operations}>
                    Go to Operations
                  </a>
                </p>
              </Empty>
            )}
          </div>
        </ErrorBoundary>
      </main>
      <div className="sr-only" aria-live="polite">
        {message}
      </div>
    </div>
  );
}
