package org.neoboard;

import android.app.Activity;
import android.bluetooth.*;
import android.content.*;
import android.media.AudioManager;
import android.os.*;
import java.util.concurrent.Executors;

public class HidService {
    private final Activity act;
    private final BluetoothAdapter adapter;
    private final Handler io;
    private BluetoothHidDevice hid;
    private volatile BluetoothDevice host;
    private volatile boolean registered;
    private volatile String error = "";

    // Report 1: keyboard. Report 2: media keys.
    private static final int[] DESC = {
        0x05,1,0x09,6,0xA1,1,0x85,1,0x05,7,0x19,0xE0,0x29,0xE7,0x15,0,0x25,1,0x75,1,0x95,8,0x81,2,
        0x95,1,0x75,8,0x81,1,0x95,6,0x75,8,0x15,0,0x25,0x65,0x05,7,0x19,0,0x29,0x65,0x81,0,0xC0,
        0x05,0x0C,0x09,1,0xA1,1,0x85,2,0x15,0,0x26,0xFF,3,0x19,0,0x2A,0xFF,3,0x75,16,0x95,1,0x81,0,0xC0};

    public HidService(Activity a) {
        act = a;
        adapter = BluetoothAdapter.getDefaultAdapter();
        HandlerThread t = new HandlerThread("hid");
        t.start();
        io = new Handler(t.getLooper());
    }

    public void start() {
        try {
            if (adapter == null || !adapter.isEnabled()) { error = "Turn Bluetooth on, then tap Reconnect"; return; }
            error = "";
            if (hid != null) { if (!registered) register(); return; }
            boolean ok = adapter.getProfileProxy(act, new BluetoothProfile.ServiceListener() {
                public void onServiceConnected(int p, BluetoothProfile proxy) { hid = (BluetoothHidDevice) proxy; register(); }
                public void onServiceDisconnected(int p) { hid = null; host = null; registered = false; }
            }, BluetoothProfile.HID_DEVICE);
            if (!ok) error = "This phone does not support Bluetooth HID Device";
        } catch (SecurityException e) { error = "Allow the Nearby devices permission"; }
    }

    private void register() {
        byte[] d = new byte[DESC.length];
        for (int i = 0; i < d.length; i++) d[i] = (byte) DESC[i];
        BluetoothHidDeviceAppSdpSettings sdp = new BluetoothHidDeviceAppSdpSettings(
            "NEOBOARD", "Phone keyboard", "NEOBOARD", BluetoothHidDevice.SUBCLASS1_COMBO, d);
        hid.registerApp(sdp, null, null, Executors.newSingleThreadExecutor(), new BluetoothHidDevice.Callback() {
            @Override public void onAppStatusChanged(BluetoothDevice dev, boolean reg) {
                registered = reg;
                if (reg && dev != null) hid.connect(dev);
            }
            @Override public void onConnectionStateChanged(BluetoothDevice dev, int state) {
                if (state == BluetoothProfile.STATE_CONNECTED) { host = dev; error = ""; }
                else if (state == BluetoothProfile.STATE_DISCONNECTED) host = null;
            }
            @Override public void onGetReport(BluetoothDevice dev, byte type, byte id, int size) {
                hid.replyReport(dev, type, id, new byte[id == 2 ? 2 : 8]);
            }
        });
    }

    public void reconnect() {
        start();
        try {
            if (hid == null || host != null) return;
            for (BluetoothDevice d : adapter.getBondedDevices())
                if (d.getBluetoothClass().getMajorDeviceClass() == BluetoothClass.Device.Major.COMPUTER) { hid.connect(d); return; }
            error = "No paired computer. Tap Pair first";
        } catch (SecurityException e) { error = "Allow the Nearby devices permission"; }
    }

    public void pair() {
        start();
        Intent i = new Intent(BluetoothAdapter.ACTION_REQUEST_DISCOVERABLE);
        i.putExtra(BluetoothAdapter.EXTRA_DISCOVERABLE_DURATION, 180);
        act.startActivity(i);
    }

    public boolean send(final int mods, final int key) {
        if (host == null) return false;
        io.post(() -> {
            report(1, new byte[]{(byte) mods, 0, (byte) key, 0, 0, 0, 0, 0});
            SystemClock.sleep(12);
            report(1, new byte[8]);
            SystemClock.sleep(12);
        });
        return true;
    }

    public boolean media(final int usage) {
        if (host == null) return false;
        io.post(() -> {
            report(2, new byte[]{(byte) usage, (byte) (usage >> 8)});
            SystemClock.sleep(20);
            report(2, new byte[2]);
        });
        return true;
    }

    private void report(int id, byte[] data) {
        try {
            BluetoothDevice h = host;
            if (hid != null && h != null && !hid.sendReport(h, id, data)) error = "A key report failed";
        } catch (SecurityException e) { error = "Permission lost"; }
    }

    public String getHostName() {
        try { return host == null ? "" : String.valueOf(host.getName()); }
        catch (SecurityException e) { return "Computer"; }
    }
    public boolean isRegistered() { return registered; }
    public String getError() { return error; }
    public int battery() {
        return ((BatteryManager) act.getSystemService(Context.BATTERY_SERVICE))
            .getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
    }
    public void buzz() {
        ((Vibrator) act.getSystemService(Context.VIBRATOR_SERVICE))
            .vibrate(VibrationEffect.createOneShot(18, VibrationEffect.DEFAULT_AMPLITUDE));
    }
    public void click() {
        ((AudioManager) act.getSystemService(Context.AUDIO_SERVICE))
            .playSoundEffect(AudioManager.FX_KEY_CLICK, 0.6f);
    }
}
