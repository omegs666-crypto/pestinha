"""Reads Windows toast notifications when Pestinha has a packaged identity."""

import asyncio
import ctypes
import sys


ERROR_INSUFFICIENT_BUFFER = 122


def tem_identidade_pacote():
    if sys.platform != "win32":
        return False
    try:
        tamanho = ctypes.c_uint32(0)
        status = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(tamanho), None)
        return status == ERROR_INSUFFICIENT_BUFFER
    except (AttributeError, OSError):
        return False


def dividir_texto(linhas):
    textos = [str(linha or "").strip() for linha in linhas if str(linha or "").strip()]
    return (textos[0], "\n".join(textos[1:])) if textos else ("", "")


def _co_iniciar():
    try:
        return ctypes.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
    except (AttributeError, OSError):
        return False


def _co_parar(iniciado):
    if iniciado:
        ctypes.windll.ole32.CoUninitialize()


async def _ler():
    from winrt.windows.ui.notifications import KnownNotificationBindings, NotificationKinds
    from winrt.windows.ui.notifications.management import (
        UserNotificationListenerAccessStatus,
        UserNotificationListener,
    )

    listener = UserNotificationListener.get_current()
    acesso = await listener.request_access_async()
    if acesso != UserNotificationListenerAccessStatus.ALLOWED:
        return {"estado": "sem_permissao", "itens": []}

    notificacoes = await listener.get_notifications_async(NotificationKinds.TOAST)
    itens = []
    for aviso in notificacoes:
        try:
            binding = aviso.notification.visual.get_binding(KnownNotificationBindings.get_toast_generic())
            linhas = [str(elemento.text or "") for elemento in binding.get_text_elements()]
            titulo, corpo = dividir_texto(linhas)
            if not titulo and not corpo:
                continue
            info_app = getattr(aviso, "app_info", None)
            display = getattr(getattr(info_app, "display_info", None), "display_name", None)
            nome_app = display or "Aplicativo"
            itens.append({
                "id": str(int(aviso.id)),
                "app": str(nome_app)[:80],
                "titulo": titulo[:200],
                "corpo": corpo[:1200],
                "quando": str(aviso.creation_time),
            })
        except Exception:
            continue
    return {"estado": "disponivel", "itens": itens[:40]}


def listar():
    if sys.platform != "win32":
        return {"estado": "nao_windows", "itens": []}
    if not tem_identidade_pacote():
        return {"estado": "requer_msix", "itens": []}
    iniciado = _co_iniciar()
    try:
        return asyncio.run(_ler())
    except ImportError:
        return {"estado": "componente_ausente", "itens": []}
    except Exception:
        return {"estado": "indisponivel", "itens": []}
    finally:
        _co_parar(iniciado)


def dispensar(identificador):
    if not tem_identidade_pacote():
        return {"estado": "requer_msix", "itens": []}
    iniciado = _co_iniciar()
    try:
        from winrt.windows.ui.notifications.management import UserNotificationListener

        listener = UserNotificationListener.get_current()
        listener.remove_notification(int(identificador))
        return listar()
    except ImportError:
        return {"estado": "componente_ausente", "itens": []}
    except (TypeError, ValueError):
        return {"estado": "id_invalido", "itens": []}
    except Exception:
        return {"estado": "indisponivel", "itens": []}
    finally:
        _co_parar(iniciado)


def limpar():
    if not tem_identidade_pacote():
        return {"estado": "requer_msix", "itens": []}
    iniciado = _co_iniciar()
    try:
        from winrt.windows.ui.notifications.management import UserNotificationListener

        UserNotificationListener.get_current().clear_notifications()
        return listar()
    except ImportError:
        return {"estado": "componente_ausente", "itens": []}
    except Exception:
        return {"estado": "indisponivel", "itens": []}
    finally:
        _co_parar(iniciado)
