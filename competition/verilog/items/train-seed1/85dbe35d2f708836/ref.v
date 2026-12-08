module logic_4bd95d (
    input clk,
    input srst_n,
    input step,
    output reg [2:0] cnt,
    output done
);
  wire last = (cnt == 3'd6);
  always @(posedge clk) begin
    if (!srst_n) begin cnt <= 3'd0; end
    else begin
      if (step) cnt <= last ? 3'd0 : cnt + 1'b1;
    end
  end
  assign done = last;
endmodule
