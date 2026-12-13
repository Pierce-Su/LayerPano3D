"""Task-authorized read-only campaign+GPU watchdog; no inference replay."""
import runpy
import sys
root='/home/pierce/.hermes/kanban/workspaces/t_07c283e2'
sys.path.insert(0,root)
runpy.run_path(root+'/campaign_watchdog.py',run_name='__main__')
