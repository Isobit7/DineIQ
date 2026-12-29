import pandas as pd
import pytest

from src.analytics.insights import visible_profiles
from ui.components.cards import _track


def test_loss_and_profit_start_at_shared_zero():
    assert 'margin-left:25.00%;width:25.00%' in _track(-5,10,True,'red','bar')
    assert 'margin-left:50.00%;width:50.00%' in _track(10,10,True,'black','bar')
    assert 'width:0.00%' in _track(0,0,False,'black','bar')

def test_visible_group_statistics():
    rows=pd.DataFrame(dict(RestaurantID=[1,2,3,4],cluster_id=[0,0,1,0],cluster_label=['A','A','B','A'],
        margin=[-.1,.2,.3,.85],total_revenue=[1,2,3,40],orders=5,cost_burden=.3,agg_all=.4,gpi=70))
    selected=visible_profiles(rows.iloc[:3])
    assert selected.branch_share.tolist()==pytest.approx([2/3,1/3])
    assert selected.iloc[0].margin_median==pytest.approx(.05)
    assert selected.cluster_total_revenue.sum()==6
    assert visible_profiles(rows.iloc[:2]).branch_share.tolist()==[1]
