module unit_c91c85 (
    input clk,
    input rst_n,
    input din,
    output reg q
);
  reg [2:0] cnt;
  always @(posedge clk) begin
    if (!rst_n) begin q <= 1'b0; cnt <= 3'd0; end
    else begin
      if (din == q) begin cnt <= 3'd0; end
      else if (cnt == 3'd5) begin q <= din; cnt <= 3'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
