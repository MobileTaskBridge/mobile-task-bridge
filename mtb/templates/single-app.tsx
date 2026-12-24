import React, { lazy, Suspense, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { OSProvider, useOS } from './os/OSContext';
import { ActivityContext } from './os/ActivityContext';
import { dataLoaderByAppId } from './os/data/appRegistry';
import { runAppDataLoaderModule } from './os/appDataLoaderReady';

const id = '__APP_ID__';
// Mirror the upstream lazy data loading sequence. The marker below mounts only
// after the component and the selected fixture have both resolved.
const App = lazy(async () => {
  const loader = dataLoaderByAppId.get(id);
  if (loader) await runAppDataLoaderModule(await loader());
  return import('./__COMPONENT__');
});

function SingleApp() {
  const { state, launchApp } = useOS();
  useEffect(() => { launchApp(id); }, [launchApp]);
  const task = state.tasks.find(item => item.taskId === state.activeTaskId);
  const activity = task?.stack.at(-1);
  if (!task || !activity || activity.appId !== id) return null;
  const value = { appId: id, taskId: task.taskId, activityId: activity.activityId };
  return <ActivityContext.Provider value={value}>
    <Suspense fallback={null}>
      <App />
      <span id="mtb-ready" hidden />
    </Suspense>
  </ActivityContext.Provider>;
}

createRoot(document.getElementById('root')!).render(<OSProvider>__MTB_ROOT__</OSProvider>);
