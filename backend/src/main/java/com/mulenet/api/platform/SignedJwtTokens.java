package com.mulenet.api.platform;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jose.crypto.MACVerifier;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import java.text.ParseException;

final class SignedJwtTokens {
    private SignedJwtTokens() {}

    static String sign(JWTClaimsSet claims, byte[] key) {
        try {
            SignedJWT token = new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.HS256).build(), claims);
            token.sign(new MACSigner(key));
            return token.serialize();
        } catch (JOSEException failure) {
            throw new IllegalArgumentException("Could not sign token", failure);
        }
    }

    static JWTClaimsSet verify(String compact, byte[] key) {
        try {
            SignedJWT token = SignedJWT.parse(compact);
            if (!JWSAlgorithm.HS256.equals(token.getHeader().getAlgorithm()) || !token.verify(new MACVerifier(key))) {
                throw new IllegalArgumentException("Invalid signed token");
            }
            return token.getJWTClaimsSet();
        } catch (ParseException | JOSEException failure) {
            throw new IllegalArgumentException("Invalid signed token", failure);
        }
    }
}
