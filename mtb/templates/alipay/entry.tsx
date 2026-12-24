import React, { useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import { OSProvider, useOS } from './os/OSContext';
import { ActivityContext } from './os/ActivityContext';
import AlipayApp from './apps/Alipay/AlipayApp';

function SingleApp() {
  const { state, launchApp } = useOS();
  useEffect(() => { launchApp('alipay'); }, [launchApp]);
  const task = state.tasks.find(item => item.taskId === state.activeTaskId);
  const activity = task?.stack.at(-1);
  if (!task || !activity || activity.appId !== 'alipay') return null;
  const value = { appId: 'alipay', taskId: task.taskId, activityId: activity.activityId };
  return <ActivityContext.Provider value={value}><AlipayApp /></ActivityContext.Provider>;
}

createRoot(document.getElementById('root')!).render(<OSProvider><SingleApp /></OSProvider>);
