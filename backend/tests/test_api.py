def auth(token): return {"Authorization":f"Bearer {token}"}

def test_registration_and_duplicate_email(client):
    payload={"name":"A Person","email":"a@example.com","password":"Password123"}
    assert client.post('/api/auth/register',json=payload).status_code==201
    assert client.post('/api/auth/register',json=payload).status_code==409

def test_login_rejects_wrong_password(client):
    client.post('/api/auth/register',json={"name":"A Person","email":"a@example.com","password":"Password123"})
    assert client.post('/api/auth/login',json={"email":"a@example.com","password":"wrongpass"}).status_code==401

def test_event_admin_only_and_unique_code(client, user_token, admin_token, event_payload):
    assert client.post('/api/events',json=event_payload,headers=auth(user_token)).status_code==403
    first=client.post('/api/events',json=event_payload,headers=auth(admin_token)); assert first.status_code==201
    assert client.post('/api/events',json=event_payload,headers=auth(admin_token)).status_code==409

def test_booking_decrements_and_cancellation_restores_seats(client,user_token,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json(); eid=event['id']
    booking=client.post(f'/api/events/{eid}/book',json={"tickets":3},headers=auth(user_token))
    assert booking.status_code==201 and booking.json()['total_price']==3750
    assert client.get('/api/events',headers=auth(user_token)).json()[0]['seats_available']==7
    cancelled=client.post(f"/api/bookings/{booking.json()['id']}/cancel",headers=auth(user_token))
    assert cancelled.status_code==200 and cancelled.json()['status']=='cancelled'
    assert client.get('/api/events',headers=auth(user_token)).json()[0]['seats_available']==10
    assert client.post(f"/api/bookings/{booking.json()['id']}/cancel",headers=auth(user_token)).status_code==409

def test_invalid_ticket_count_does_not_change_inventory(client,user_token,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    assert client.post(f"/api/events/{event['id']}/book",json={"tickets":0},headers=auth(user_token)).status_code==422
    assert client.post(f"/api/events/{event['id']}/book",json={"tickets":-2},headers=auth(user_token)).status_code==422
    assert client.post(f"/api/events/{event['id']}/book",json={"tickets":11},headers=auth(user_token)).status_code==409
    assert client.get('/api/events',headers=auth(user_token)).json()[0]['seats_available']==10

def test_user_cannot_cancel_another_users_booking(client,user_token,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    booking=client.post(f"/api/events/{event['id']}/book",json={"tickets":1},headers=auth(user_token)).json()
    other=client.post('/api/auth/register',json={"name":"Other User","email":"other@example.com","password":"Password123"}).json()['access_token']
    assert client.post(f"/api/bookings/{booking['id']}/cancel",headers=auth(other)).status_code==403

def test_search_filters_by_category_and_price(client,user_token,admin_token,event_payload):
    client.post('/api/events',json=event_payload,headers=auth(admin_token))
    result=client.get('/api/events/search?category=concert&min_price=1000&max_price=1500',headers=auth(user_token))
    assert result.status_code==200 and len(result.json())==1

def test_booking_requires_authentication(client,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    assert client.post(f"/api/events/{event['id']}/book",json={"tickets":1}).status_code==401

def test_add_seats_is_admin_only(client,user_token,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    assert client.post(f"/api/events/{event['id']}/add-seats",json={"seats":5},headers=auth(user_token)).status_code==403
    updated=client.post(f"/api/events/{event['id']}/add-seats",json={"seats":5},headers=auth(admin_token))
    assert updated.status_code==200 and updated.json()['seats_available']==15

def test_event_with_booking_history_cannot_be_deleted(client,user_token,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    client.post(f"/api/events/{event['id']}/book",json={"tickets":1},headers=auth(user_token))
    assert client.delete(f"/api/events/{event['id']}",headers=auth(admin_token)).status_code==409

def test_past_event_cannot_be_booked(client,user_token,admin_token,event_payload):
    from datetime import datetime,timedelta,timezone
    event_payload['starts_at']=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    assert client.post(f"/api/events/{event['id']}/book",json={"tickets":1},headers=auth(user_token)).status_code==409

def test_update_rejects_duplicate_event_code(client,admin_token,event_payload):
    first=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    second_payload={**event_payload,"event_code":"LIVE-002","name":"Another Night"}
    second=client.post('/api/events',json=second_payload,headers=auth(admin_token)).json()
    duplicate_update={**second_payload,"event_code":first['event_code']}
    assert client.put(f"/api/events/{second['id']}",json=duplicate_update,headers=auth(admin_token)).status_code==409

def test_cancel_is_rejected_after_event_starts(client,user_token,admin_token,event_payload):
    from datetime import datetime,timedelta,timezone
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    booking=client.post(f"/api/events/{event['id']}/book",json={"tickets":1},headers=auth(user_token)).json()
    # Simulate event start by moving its start time into the past as an administrator.
    past_payload={**event_payload,"starts_at":(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()}
    client.put(f"/api/events/{event['id']}",json=past_payload,headers=auth(admin_token))
    assert client.post(f"/api/bookings/{booking['id']}/cancel",headers=auth(user_token)).status_code==409


def test_event_timestamps_are_returned_as_utc(client,admin_token,event_payload):
    event=client.post('/api/events',json=event_payload,headers=auth(admin_token)).json()
    assert event['starts_at'].endswith('Z') or event['starts_at'].endswith('+00:00')
