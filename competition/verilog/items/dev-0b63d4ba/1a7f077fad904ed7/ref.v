module block_7f0a3e (
    input clk,
    input reset_n,
    input raw,
    output reg clean
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (!reset_n) begin clean <= 1'b1; cnt <= 3'd0; end
    else begin
      if (raw == clean) begin cnt <= 3'd0; end
      else if (cnt == 3'd6) begin clean <= raw; cnt <= 3'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
