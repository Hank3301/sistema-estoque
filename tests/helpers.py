def post_json(client, url, payload, csrf_token):
    return client.post(url, json=payload, headers={"X-CSRF-Token": csrf_token})


def put_json(client, url, payload, csrf_token):
    return client.put(url, json=payload, headers={"X-CSRF-Token": csrf_token})


def delete_json(client, url, csrf_token):
    return client.delete(url, headers={"X-CSRF-Token": csrf_token})
