package org.kivy.android;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import java.security.GeneralSecurityException;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Keep Java cryptography entirely native; JNI sees scalar strings only. */
public final class LpdCredentialCrypto {
    private static final byte[] MAGIC = {'L','P','D','1'};
    private static final int IV_SIZE = 12;

    private LpdCredentialCrypto() {}

    private static KeyStore store() throws Exception {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore");
        keys.load(null);
        return keys;
    }

    private static SecretKey key(String alias, boolean create) throws Exception {
        KeyStore keys = store();
        if (keys.containsAlias(alias)) {
            return (SecretKey) keys.getKey(alias, null);
        }
        if (!create) throw new GeneralSecurityException("Missing key");
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setKeySize(256)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setRandomizedEncryptionRequired(true)
                .build());
        return generator.generateKey();
    }

    public static void probe() throws Exception {
        store();
    }

    public static boolean contains(String alias) throws Exception {
        return store().containsAlias(alias);
    }

    public static boolean nonExportable(String alias) throws Exception {
        return key(alias, false).getEncoded() == null;
    }

    public static void delete(String alias) throws Exception {
        KeyStore keys = store();
        if (keys.containsAlias(alias)) keys.deleteEntry(alias);
    }

    public static String encrypt(String alias, String encoded) throws Exception {
        byte[] plain = Base64.decode(encoded, Base64.NO_WRAP);
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key(alias, true));
            byte[] iv = cipher.getIV();
            if (iv.length != IV_SIZE) throw new GeneralSecurityException("Invalid IV");
            byte[] ciphertext = cipher.doFinal(plain);
            byte[] payload = new byte[MAGIC.length + IV_SIZE + ciphertext.length];
            System.arraycopy(MAGIC, 0, payload, 0, MAGIC.length);
            System.arraycopy(iv, 0, payload, MAGIC.length, IV_SIZE);
            System.arraycopy(ciphertext, 0, payload, MAGIC.length + IV_SIZE, ciphertext.length);
            return Base64.encodeToString(payload, Base64.NO_WRAP);
        } finally {
            Arrays.fill(plain, (byte) 0);
        }
    }

    public static String decrypt(String alias, String encoded) throws Exception {
        byte[] payload = Base64.decode(encoded, Base64.NO_WRAP);
        if (payload.length < MAGIC.length + IV_SIZE + 16 ||
                !Arrays.equals(MAGIC, Arrays.copyOf(payload, MAGIC.length))) {
            throw new GeneralSecurityException("Invalid payload");
        }
        byte[] iv = Arrays.copyOfRange(payload, MAGIC.length, MAGIC.length + IV_SIZE);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(alias, false), new GCMParameterSpec(128, iv));
        byte[] plain = cipher.doFinal(payload, MAGIC.length + IV_SIZE, payload.length - MAGIC.length - IV_SIZE);
        try {
            return Base64.encodeToString(plain, Base64.NO_WRAP);
        } finally {
            Arrays.fill(plain, (byte) 0);
        }
    }
}
