import os
import pytest
from connection_store import save_connection,load_connection,forget_connection,settings_path


@pytest.mark.skipif(os.name!='nt',reason='Windows DPAPI')
def test_encrypted_roundtrip_project_isolation_and_clear(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'profile'))
    project=tmp_path/'project'
    key='test-only-not-a-real-api-key-123456'
    save_connection(project,key,'test-model')
    stored=settings_path(project)
    assert project not in stored.parents
    assert key not in stored.read_text('utf-8')
    assert load_connection(project)=={'DEEPSEEK_API_KEY':key,'DEEPSEEK_MODEL':'test-model'}
    assert load_connection(tmp_path/'other-project')=={}
    save_connection(project,key+'new','updated-model')
    assert load_connection(project)['DEEPSEEK_MODEL']=='updated-model'
    forget_connection(project)
    assert not stored.exists() and load_connection(project)=={}


def test_invalid_configuration_fails_without_echoing_secret(tmp_path,monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'profile'))
    with pytest.raises(ValueError,match='密钥'):save_connection(tmp_path,'','m')
    path=settings_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text('{"protected_key":"broken","model":"m"}',encoding='utf-8')
    assert load_connection(tmp_path)=={}


@pytest.mark.skipif(os.name!='nt',reason='Windows DPAPI')
def test_agent_reads_saved_connection_without_session(tmp_path,monkeypatch):
    import agent
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'profile'))
    monkeypatch.setattr(agent,'ROOT',tmp_path/'project')
    save_connection(agent.ROOT,'test-key-restart','test-model')
    assert agent.config()['DEEPSEEK_API_KEY']=='test-key-restart'
    assert agent.config()['DEEPSEEK_MODEL']=='test-model'


@pytest.mark.skipif(os.name!='nt',reason='Windows DPAPI')
def test_connection_form_save_reopen_blank_keep_and_clear(tmp_path,monkeypatch):
    import sys
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
    import agent
    import event_workspace
    monkeypatch.setenv('LOCALAPPDATA',str(tmp_path/'profile'))
    monkeypatch.setattr(agent,'ROOT',tmp_path/'project')
    monkeypatch.setattr(event_workspace,'ROOT',agent.ROOT)
    script='''
import streamlit as st
from event_workspace import connection
connection()
'''
    def open_dialog():
        app=AppTest.from_string(script,default_timeout=30).run()
        return app
    app=open_dialog()
    next(w for w in app.text_input if w.label=='API 密钥').set_value('test-form-key-not-real')
    next(w for w in app.text_input if w.label=='模型名称').set_value('test-model')
    next(w for w in app.button if w.label=='保存连接设置').click().run()
    assert not app.exception
    assert load_connection(agent.ROOT)['DEEPSEEK_API_KEY']=='test-form-key-not-real'
    app=open_dialog()
    assert next(w for w in app.text_input if w.label=='API 密钥').value==''
    next(w for w in app.text_input if w.label=='模型名称').set_value('model-updated')
    next(w for w in app.button if w.label=='保存连接设置').click().run()
    assert not app.exception
    assert load_connection(agent.ROOT)=={'DEEPSEEK_API_KEY':'test-form-key-not-real','DEEPSEEK_MODEL':'model-updated'}
    app=open_dialog()
    next(w for w in app.button if w.label=='清除本机已保存连接').click().run()
    assert not app.exception and load_connection(agent.ROOT)=={}
