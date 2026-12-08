module block_70f28b (
    input clk,
    input reset_n,
    input raw,
    output reg clean,
    output reg changed
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (!reset_n) begin clean <= 1'b0; cnt <= 3'd0; changed <= 1'b0; end
    else begin
      changed <= 1'b0;
      if (raw == clean) begin cnt <= 3'd0; end
      else if (cnt == 3'd5) begin clean <= raw; cnt <= 3'd0; changed <= 1'b1; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
