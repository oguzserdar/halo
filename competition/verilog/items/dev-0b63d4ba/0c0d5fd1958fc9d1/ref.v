module block_f42376 (
    input clk,
    input rst,
    input din,
    output reg q
);
  reg [1:0] cnt;
  always @(posedge clk) begin
    if (rst) begin q <= 1'b1; cnt <= 2'd0; end
    else begin
      if (din == q) begin cnt <= 2'd0; end
      else if (cnt == 2'd2) begin q <= din; cnt <= 2'd0; end
      else cnt <= cnt + 1'b1;
    end
  end
endmodule
